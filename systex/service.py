import platform
import ipaddress
import socket
import sys
import threading
import time
from pathlib import Path

import psutil

from . import __version__, diagnostics, lab
from .store import Store, digest


ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = {p.name: p for p in sorted((ROOT / "examples").glob("*.json"))}

_offline_installed = False


def enable_offline():
    """Restrict new Internet sockets in the product Python process to loopback."""
    global _offline_installed
    if _offline_installed:
        return

    def local_only(event, args):
        if event == "socket.getaddrinfo":
            host = args[0]
        elif event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
            sock, addr = args[0], args[-1]
            if sock.family not in (socket.AF_INET, socket.AF_INET6) or not isinstance(addr, tuple):
                return
            host = addr[0]
        else:
            return
        if host is None or host in ("localhost", b"localhost"):
            return
        try:
            if ipaddress.ip_address(host.decode("ascii") if isinstance(host,bytes) else host).is_loopback:
                return
        except (ValueError, UnicodeError):
            pass
        raise PermissionError("오프라인 모드에서는 외부 주소에 연결할 수 없습니다.")

    sys.addaudithook(local_only)
    _offline_installed = True


def runtime():
    return {"runtime_os": platform.system(), "architecture": platform.machine(),
            "python": platform.python_version(), "version": __version__, "app_rss_bytes": psutil.Process().memory_info().rss,
            "offline": True, "selected_model": None, "inference_device": None,
            "supported_versions": diagnostics.VERSIONS, "energy_wh": None}


class Service:
    def __init__(self, directory=None):
        self.store = Store(directory)
        self.jobs = threading.BoundedSemaphore(2)

    def diagnose(self, raw):
        start = time.monotonic()
        payload = diagnostics.diagnose(raw)
        data = payload["snapshot"]
        payload["elapsed_seconds"] = time.monotonic() - start
        run = self.store.begin("diagnosis", f"{data['os_family']} · {data['snapshot_id']}", data["source_kind"],
                               {"input_sha256": payload["input_sha256"], "engine": payload["engine_version"]}, raw)
        self.store.finish(run, "completed", payload)
        return self.store.get(run)

    def execute(self, kind, label, source, config, work, background=False):
        if not self.jobs.acquire(blocking=False):
            raise ValueError("다른 작업이 실행 중입니다. 완료 후 다시 시도하세요.")
        try:
            run = self.store.begin(kind, label, source, config)
        except BaseException:
            self.jobs.release()
            raise

        def perform():
            started = time.monotonic()
            try:
                output = work(run)
                status = output.get("status", "completed")
                output["total_elapsed_seconds"] = time.monotonic() - started
                output["app_rss_bytes_at_finish"] = psutil.Process().memory_info().rss
                self.store.finish(run, status, output)
            except Exception as exc:
                # Do not store source inputs, backend messages or local paths on unexpected errors.
                partial = self.store.get(run)["payload"]
                partial["reason"] = str(exc) if isinstance(exc, ValueError) else f"실행 오류 ({type(exc).__name__})"
                partial["total_elapsed_seconds"] = time.monotonic() - started
                self.store.finish(run, "error", partial)
            finally:
                self.jobs.release()
        if background:
            threading.Thread(target=perform, name=f"systex-{kind}", daemon=True).start()
        else:
            perform()
        return self.store.get(run)

    def fuzz(self, target, version, seed, cases, seconds, background=False):
        lab.validate(target, version, seed, cases, seconds)
        config = dict(target=target, version=version, seed=seed, cases=cases, seconds=seconds)
        def perform(run):
            return lab.run_lab(**config, run_id=run, cancelled=lambda: self.store.should_stop(run),
                               progress=lambda value: self.store.progress(run, value))
        return self.execute("lab", f"{target} · {version}", "educational_model", config,
                            perform, background)

    def _source(self, run_id, kinds):
        record = self.store.get(run_id)
        if record["kind"] not in kinds or record["status"] != "completed":
            raise ValueError("검사를 완료한 실행 기록을 선택하세요.")
        return record

    def reproduce(self, run_id):
        record = self.store.get(run_id)
        payload = record["payload"]
        saved_partial = (record["kind"] == "lab" and record["status"] in ("cancelled", "timeout", "interrupted")
                         and payload.get("engine_version") and payload.get("findings"))
        if record["kind"] not in ("lab", "diagnosis") or (record["status"] != "completed" and not saved_partial):
            raise ValueError("완료한 검사 또는 원본 실패 입력이 보존된 시험을 선택하세요.")
        def repeat(_):
            if record["kind"] == "lab":
                return {**lab.replay(payload), "source_run_id": run_id}
            fresh = diagnostics.diagnose(self.store.raw(run_id))
            keys = ("input_sha256", "results", "evidence", "engine_version")
            match = all(fresh[k] == record["payload"][k] for k in keys)
            return {"source_run_id": run_id, "attempted": 1, "reproduced": int(match), "input_sha256": fresh["input_sha256"],
                    "results": fresh["results"], "evidence": fresh["evidence"]}
        return self.execute("replay", f"재현 · {record['label']}", record["source_kind"],
                            self._source_reference(record), repeat)

    @staticmethod
    def _source_reference(record):
        reference = {"source_id": record["id"], "source_sha256": record["output_sha256"]}
        snapshot = record["payload"].get("snapshot")
        if snapshot:
            reference["source_snapshot_id"] = snapshot["snapshot_id"]
        return reference

    def compare(self, before, after):
        a = self._source(before, ("diagnosis", "lab"))
        b = self._source(after, (a["kind"],))
        if before == after:
            raise ValueError("서로 다른 두 실행을 선택하세요.")
        def comparison(_):
            x, y = a["payload"], b["payload"]
            if a["kind"] == "diagnosis":
                comparison = diagnostics.compare(x, y)
                comparison["source_evidence"] = {"before": x["evidence"], "after": y["evidence"]}
                return comparison
            same = all(x.get(k) == y.get(k) for k in ("target_id", "engine_version", "budget", "input_corpus_sha256",
                                                      "executed", "runtime_os", "architecture"))
            return {"comparable": same, "reason": "같은 시험 조건 및 입력열" if same else "시험 조건 또는 입력열이 다릅니다.",
                    "before": {k:x[k] for k in ("target_version","executed","violations","unique_findings","input_corpus_sha256")},
                    "after": {k:y[k] for k in ("target_version","executed","violations","unique_findings","input_corpus_sha256")},
                    "violation_delta": y["violations"] - x["violations"] if same else None}
        return self.execute("compare", "변경 전후 비교", a["source_kind"] if a["source_kind"] == b["source_kind"] else "mixed",
                            {"before": before, "after": after, "before_sha256": a["output_sha256"],
                             "after_sha256": b["output_sha256"]}, comparison)

    def model(self, run_id, model, background=False):
        from .models import analyze
        if model not in ("e2b","e4b"):
            raise ValueError("등록된 모델을 선택하세요.")
        record = self._source(run_id, ("diagnosis", "lab"))
        return self.execute("model", f"Gemma 4 {model.upper()} · {record['label']}", record["source_kind"],
                            {"model": model, **self._source_reference(record)},
                            lambda _: analyze(record["payload"], model), background)

    def benchmark(self, ids, mode, seconds, background=False, protocol="all_checks"):
        from .benchmark import compare_models
        if not 1 <= len(ids) <= 32 or len(set(ids)) != len(ids):
            raise ValueError("서로 다른 설정 진단 기록 1~32개를 선택하세요.")
        if protocol not in ("all_checks", "representative"):
            raise ValueError("등록된 모델 설명 범위를 선택하세요.")
        rows = [self._source(i, ("diagnosis",)) for i in ids]
        raw = [self.store.raw(i) for i in ids]
        # Each arm includes educational parser/state trials alongside snapshot diagnoses.
        return self.execute("benchmark", "AI 없음 · E2B · E4B", "mixed",
                            {"source_ids": ids, "mode": mode, "seconds": seconds, "protocol": protocol,
                             "inputs_sha256": digest([r["config"] for r in rows])},
                            lambda run: compare_models(raw, mode=mode, seconds=seconds, protocol=protocol,
                                                       checkpoint=lambda state: self.store.progress(run, state)), background)

    def evaluate(self):
        from .evaluation import evaluate
        return self.execute("evaluation", "독립 설정 평가 묶음", "synthetic_fixture", {}, lambda _: evaluate())
