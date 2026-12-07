"""Pi 한 대에서 검증된 로컬 GGUF 하나를 열고 관측 기록을 설명한다."""

import hashlib
import http.client
import json
import os
import platform
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, ExitStack
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "models/manifest.json").read_text(encoding="utf-8"))
MODELS = MANIFEST["models"]
SAFE_STRINGS = {"linux", "windows", "not_collected", "ambiguous", "rejected", "audit", "log", "trace"}
UNCERTAINTIES = ["observed", "insufficient", "outside_scope"]
SHAPE = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "check_id": {"type": "string"},
        "evidence_ids": {"type": "array", "items": {"type": "string"}},
        "explanation": {"type": "string", "minLength": 1, "maxLength": 80},
        "uncertainty": {"type": "string", "enum": UNCERTAINTIES},
    }, "required": ["check_id", "evidence_ids", "explanation", "uncertainty"],
}


class Unavailable(Exception):
    pass


def pi_device():
    if sys.platform != "linux" or platform.machine().lower() not in ("aarch64", "arm64"):
        return None
    try:
        name = Path("/proc/device-tree/model").read_bytes().rstrip(b"\x00").decode("ascii")
    except (OSError, UnicodeError):
        return None
    return name if re.fullmatch(r"Raspberry Pi 5 Model B(?: Rev [0-9.]+)?", name) else None


def model_dir():
    return Path(os.environ.get("SYSTEX_MODEL_DIR", Path.home() / ".local/share/systex/models")).expanduser()


def verify_file(path, spec, deadline=None):
    if not path.is_file() or path.stat().st_size != spec["size_bytes"]:
        raise ValueError("GGUF 파일 크기가 manifest와 다릅니다.")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(4 * 1024 * 1024):
            if deadline is not None:
                remaining(deadline)
            digest.update(chunk)
    if digest.hexdigest() != spec["sha256"]:
        raise ValueError("GGUF 파일 SHA-256이 manifest와 다릅니다.")


def hash_json(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def observations(record):
    from .diagnostics import RULES, STATUSES, VERSIONS
    from .lab_worker import TARGETS

    names = {rule.id: rule.field for rule in RULES}
    names.update({key: key for key in (*TARGETS.values(), "input_rejection")})
    values = SAFE_STRINGS.union(*VERSIONS.values())

    def safe_value(value):
        if value is None or type(value) is bool:
            return value
        if type(value) is int and 0 <= value <= 65536:
            return value
        if type(value) is str and value in values:
            return value
        if type(value) is list and len(value) <= 12:
            return [safe_value(x) if type(x) in (int, str) else None for x in value]
        return None

    projected = []
    for row in record.get("results", []):
        key, status = row.get("check_id"), row.get("status")
        if key not in names or status not in STATUSES:
            continue
        evidence = []
        for eid in dict.fromkeys(row.get("evidence_ids", [])):
            if not re.fullmatch(r"[ELMG][0-9]{3,6}", eid) or eid not in record["evidence"]:
                raise ValueError("검사 결과에 연결된 근거 ID를 확인할 수 없습니다.")
            source = record["evidence"][eid]
            datum = {"id": eid}
            for field in ("value", "expected", "observed"):
                if field in source:
                    datum[field] = safe_value(source[field])
            if source.get("field") == "os_version" and source.get("value") is not None and datum.get("value") is None:
                datum["value"] = "outside_supported_versions"
            if source.get("kind") in ("fact", "gap", "inventory", "scope"):
                datum["kind"] = source["kind"]
            evidence.append(datum)
        item = {"check_id": key, "field": names[key], "status": status, "evidence": evidence}
        if type(row.get("expected_value")) is bool:
            item["criterion"] = row["expected_value"]
        projected.append(item)
    if not projected:
        raise ValueError("설명할 진단 또는 번들 시험 기록이 없습니다.")
    return projected


def grade(answer, item):
    if type(answer) is not dict or set(answer) != set(SHAPE["required"]):
        raise ValueError("구조화 응답의 필드가 맞지 않습니다.")
    ids = answer["evidence_ids"]
    if (answer["check_id"] != item["check_id"] or answer["uncertainty"] not in UNCERTAINTIES
            or type(answer["explanation"]) is not str or not 1 <= len(answer["explanation"].strip()) <= 80
            or re.search(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]", answer["explanation"]) is not None
            or type(ids) is not list or len(ids) > 160
            or any(type(eid) is not str or not re.fullmatch(r"[ELMG][0-9]{3,6}", eid) for eid in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("검사 ID·근거 ID·설명·불확실성 형식을 확인하세요.")
    expected = {datum["id"] for datum in item["evidence"]}
    text_refs = set(re.findall(r"(?<![A-Za-z0-9_])[ELMG][0-9]{3,}(?![A-Za-z0-9_])", answer["explanation"]))
    verified = set(ids) <= expected and text_refs <= set(ids) and (bool(ids) or not expected)
    uncertainty = {"unknown": "insufficient", "not_run": "insufficient",
                   "not_applicable": "outside_scope"}.get(item["status"], "observed")
    return {"citations_verified": verified, "evidence_exact": verified and set(ids) == expected,
            "uncertainty_match": answer["uncertainty"] == uncertainty}


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("모델 실행 시간 예산을 소진했습니다.")
    return seconds


def setting(name, default, low, high):
    try:
        value = int(os.environ.get("SYSTEX_" + name, default))
    except ValueError:
        value = low - 1
    if not low <= value <= high:
        raise ValueError(f"SYSTEX_{name}은 {low}~{high} 범위의 정수여야 합니다.")
    return value


def parameters():
    return {"context": 2048, "input_tokens": setting("INPUT_TOKENS", 1024, 128, 1400),
            "output_tokens": setting("OUTPUT_TOKENS", 192, 32, 512),
            "threads": setting("MODEL_THREADS", 4, 1, 4), "parallel": 1,
            "request_seconds": setting("MODEL_REQUEST_SECONDS", 600, 1, 600),
            "temperature": 0, "seed": 42, "enable_thinking": False, "warmup": False}


def exchange(port, key, route, deadline, payload=None):
    # HTTPConnection은 프록시 설정·DNS·리디렉션·원격 fallback을 사용하지 않는다.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=remaining(deadline))
    try:
        body = None if payload is None else json.dumps(payload, ensure_ascii=True).encode("ascii")
        conn.request("GET" if body is None else "POST", route, body=body,
                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status == 503:
            raise ConnectionRefusedError("모델 로딩 중입니다.")
        if response.status != 200:
            raise ValueError(f"로컬 추론 API가 HTTP {response.status}을 반환했습니다.")
        data = response.read(256 * 1024 + 1)
        if len(data) > 256 * 1024:
            raise ValueError("로컬 API 응답 크기 제한을 초과했습니다.")
        return json.loads(data)
    finally:
        conn.close()


def peak_rss(pid):
    if sys.platform == "win32":
        import psutil
        try:
            return psutil.Process(pid).memory_info().peak_wset
        except psutil.Error:
            return None
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError):
        pass
    return None


# exec 직전 부모 생존을 확인한다. 강제 종료된 앱이 수 GB의 모델을 남기는 것을 방지한다.
CHILD = """import ctypes,os,signal,sys
if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid()!=int(sys.argv[1]):
    sys.exit(1)
os.execv(sys.argv[2], sys.argv[2:])
"""


@contextmanager
def session(model, config, deadline, run):
    import fcntl
    bundled = Path.home() / ".local/share/systex/llama-v1.1.1/build/bin/llama-server"
    binary = os.environ.get("SYSTEX_LLAMA_SERVER") or (str(bundled) if bundled.exists() else shutil.which("llama-server"))
    if not binary or not Path(binary).is_absolute() or not os.access(binary, os.X_OK):
        raise Unavailable("Pi에서 llama-server 실행 파일을 찾지 못했습니다.")
    path = (model_dir() / MODELS[model]["filename"]).resolve()
    if not path.exists():
        raise Unavailable("Pi 모델 디렉터리에 지정된 GGUF가 없습니다.")
    lock_dir = Path.home() / ".local/share/systex"
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (lock_dir / "inference.lock").open("a+b") as lock, tempfile.TemporaryDirectory() as tmp:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Unavailable("이 Pi에서 다른 SYSTEX 모델 실행이 진행 중입니다.") from None
        verify_file(path, MODELS[model], deadline)
        # 실행파일에는 llama.cpp 서버 동작을 바꿀 수 있는 LLAMA_*, 프록시, HF 토큰을 전달하지 않는다.
        env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "LC_ALL", "LD_LIBRARY_PATH") if k in os.environ}
        version = subprocess.check_output([binary, "--version"], env=env, timeout=min(10, remaining(deadline)),
                                          stderr=subprocess.STDOUT).decode("utf-8", "replace")
        help_text = subprocess.check_output([binary, "--help"], env=env, timeout=min(10, remaining(deadline)),
                                            stderr=subprocess.STDOUT).decode("utf-8", "replace")
        required = ["--offline", "--no-mmproj", "--reasoning-budget", "--no-webui", "--api-key-file",
                    "--n-gpu-layers", "--parallel", "--ctx-size", "--alias", "--jinja",
                    "--chat-template-kwargs", "--no-warmup"]
        if any(flag not in help_text for flag in required):
            raise Unavailable("설치된 llama-server 버전의 옵션이 실행 명세와 다릅니다.")
        run["manifest"]["runtime_version"] = version.strip()[:1000]
        key = secrets.token_hex(32)
        alias = "systex-" + secrets.token_hex(12)
        keyfile = Path(tmp) / "api-key"
        keyfile.write_text(key + "\n", encoding="ascii")
        keyfile.chmod(0o600)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as reserved:
            reserved.bind(("127.0.0.1", 0))
            port = reserved.getsockname()[1]
        args = [binary, "-m", str(path), "--host", "127.0.0.1", "--port", str(port),
                "--alias", alias, "--offline", "--no-mmproj", "--n-gpu-layers", "0",
                "--threads", str(config["threads"]), "--ctx-size", str(config["context"]),
                "--parallel", "1", "--no-webui", "--api-key-file", str(keyfile),
                "--jinja", "--chat-template-kwargs", '{"enable_thinking":false}', "--reasoning-budget", "0", "--no-warmup"]
        started = time.monotonic()
        proc = subprocess.Popen([sys.executable, "-c", CHILD, str(os.getpid()), *args],
                                env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, pass_fds=(lock.fileno(),))
        try:
            while proc.poll() is None:
                try:
                    listing = exchange(port, key, "/v1/models", min(deadline, time.monotonic() + 2))
                except (ConnectionError, TimeoutError):
                    time.sleep(min(0.2, remaining(deadline)))
                    continue
                if not any(row.get("id") == alias or alias in row.get("aliases", [])
                           for row in listing.get("data", [])):
                    raise ValueError("응답 서버의 실행 ID가 일치하지 않습니다.")
                break
            if proc.poll() is not None:
                raise ValueError(f"llama-server가 모델을 열지 못했습니다 (종료 코드 {proc.returncode}).")
            props = exchange(port, key, "/props", deadline)
            template = props.get("chat_template")
            if not isinstance(template, str) or not template or Path(props.get("model_path", "")) != path:
                raise ValueError("실행한 GGUF와 채팅 템플릿을 확인할 수 없습니다.")
            run["manifest"]["chat_template_sha256"] = hashlib.sha256(template.encode()).hexdigest()
            run["metrics"]["load_seconds"] = time.monotonic() - started
            run["inference_device"] = pi_device()
            yield lambda route, end, payload: exchange(port, key, route, end, payload)
        finally:
            run["metrics"]["model_peak_rss_bytes"] = peak_rss(proc.pid)
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            run["model_unloaded"] = proc.returncode is not None


PROMPT = """관측 기록을 한국어 한 문장(40자 이내)으로 설명하세요. check_id와 근거 id를 인용하세요.
불확실성은 자료 부족·상충이면 insufficient, 적용 밖이면 outside_scope, 관측되면 observed입니다.
실제 OS 취약성을 추정하지 마세요.
"""


def explain(call, item, config, deadline, run, checkpoint=None):
    metrics = run["metrics"]
    row = {"check_id": item["check_id"], "errors": [], "answer": None, "attempt_history": []}
    # 부분 기록을 먼저 연결해 생성 도중 시간이 끝나도 이미 끝난 시도와 현재 검사 ID를 남긴다.
    run.setdefault("annotations", []).append(row)
    messages = [{"role": "user", "content": PROMPT + json.dumps(item, ensure_ascii=False)}]
    prompt = call("/apply-template", deadline, {"messages": messages})["prompt"]
    ids = call("/tokenize", deadline, {"content": prompt, "add_special": True, "parse_special": True})["tokens"]
    if len(ids) > config["input_tokens"]:
        raise ValueError("관측 기록이 입력 토큰 예산을 초과했습니다.")
    body = {"messages": messages, "stream": False, "temperature": 0, "seed": 42,
            "max_tokens": config["output_tokens"], "response_format": {"type": "json_object", "schema": SHAPE}}
    row["input_tokens"] = len(ids)
    for attempt in range(2):
        remaining(deadline)
        metrics["attempts"] += 1
        metrics["retries"] += int(attempt > 0)
        started = time.monotonic()
        audit = {"status": "running", "seconds": None, "response_sha256": None}
        row["attempt_history"].append(audit)
        if checkpoint:
            checkpoint(run)
        try:
            response = call("/v1/chat/completions", min(deadline, started + config["request_seconds"]), body)
            audit["response_sha256"] = hash_json(response)
            audit["timings"] = {key: val for key, val in response.get("timings", {}).items()
                                if key in ("prompt_n", "prompt_ms", "predicted_n", "predicted_ms")
                                and type(val) in (int, float)}
            answer = json.loads(response["choices"][0]["message"]["content"])
            scores = grade(answer, item)
            metrics["valid_responses"] += 1
            metrics["exact_evidence"] += int(scores["evidence_exact"])
            metrics["matched_uncertainty"] += int(scores["uncertainty_match"])
            audit["status"] = "valid" if scores["citations_verified"] else "unverified"
            row.update(answer=answer, review=scores,
                       output_tokens=response.get("usage", {}).get("completion_tokens"))
            return row
        except (ValueError, KeyError, IndexError, TypeError):
            row["errors"].append("구조화 출력 또는 응답 형식 오류")
        except TimeoutError:
            audit["status"] = "timeout"
            row["errors"].append("이 검사의 생성 시간 제한을 초과했습니다.")
            raise
        finally:
            if audit["status"] == "running":
                audit["status"] = "error"
            audit["seconds"] = time.monotonic() - started
            metrics["inference_seconds"] = (metrics["inference_seconds"] or 0) + audit["seconds"]
            if checkpoint:
                checkpoint(run)
    return row


class ModelBatch(ExitStack):
    """하나의 비교 조건에서만 검증된 프로세스와 템플릿을 재사용한다."""

    def __init__(self):
        super().__init__()
        self.call = None
        self.owner = None

    def attach(self, model, config, end, run):
        if self.call is None:
            self.owner = run
            self.call = self.enter_context(session(model, config, end, run))
        else:
            if self.owner["model"] != model or self.owner["manifest"]["parameters"] != config:
                raise ValueError("모델과 설정이 같을 때만 세션을 재사용할 수 있습니다.")
            run["manifest"].update(self.owner["manifest"])
            run["inference_device"] = self.owner["inference_device"]
        return self.call


def analyze(record: dict, model: str, *, deadline=None, batch=None, checkpoint=None) -> dict:
    if model not in MODELS:
        raise ValueError("모델은 e2b 또는 e4b 중에서 선택하세요.")
    started = time.perf_counter()
    end = time.monotonic() + setting("MODEL_TOTAL_SECONDS", 3600, 1, 3600)
    if deadline is not None:
        end = min(end, deadline)
    config = parameters()
    data = observations(record)
    run = {"model": model, "status": "not_run", "reason": None, "annotations": [],
           "manifest": {**MODELS[model], "parameters": config, "runtime_version": None,
                        "chat_template": "GGUF metadata (jinja)", "chat_template_sha256": None},
           "input_sha256": hash_json(data), "observations": data, "config_sha256": hash_json(config),
           "inference_device": None, "runtime_os": platform.system(), "architecture": platform.machine(),
           "metrics": {"attempts": 0, "valid_responses": 0, "exact_evidence": 0, "matched_uncertainty": 0,
                       "retries": 0, "inference_seconds": None, "load_seconds": None,
                       "model_peak_rss_bytes": None, "energy_joules": None}, "model_unloaded": None}
    try:
        if not pi_device():
            raise Unavailable("이 환경에서 Pi 5 ARM64 로컬 추론 장치를 확인할 수 없습니다.")
        with ExitStack() as local:
            shared = batch if batch is not None else local.enter_context(ModelBatch())
            call = shared.attach(model, config, end, run)
            run["status"] = "running"
            if checkpoint:
                checkpoint(run)
            for item in data:
                explain(call, item, config, end, run, checkpoint)
        if any(row["answer"] is None for row in run["annotations"]):
            run.update(status="error", reason="구조화 응답 검증에 실패한 검사가 있습니다.")
        elif any(not row["review"]["citations_verified"] for row in run["annotations"]):
            run.update(status="unverified", reason="확인되지 않은 근거 인용이 있습니다.")
        else:
            run["status"] = "completed"
    except Unavailable as exc:
        run["reason"] = str(exc)
    except (TimeoutError, subprocess.TimeoutExpired):
        run.update(status="error", error_kind="timeout", reason="모델 실행의 시간 제한을 초과했습니다.")
    except (ValueError, OSError, KeyError, TypeError, IndexError, subprocess.SubprocessError, http.client.HTTPException) as exc:
        # 응답 본문, 사용자 자료, 실행 인수에 포함된 경로를 오류에 반영하지 않는다.
        run.update(status="error", reason=(str(exc) if type(exc) is ValueError else f"로컬 모델 실행 오류 ({type(exc).__name__})"))
    run["metrics"]["elapsed_seconds"] = time.perf_counter() - started
    run["metrics"]["app_peak_rss_bytes"] = peak_rss(os.getpid())
    run["output_sha256"] = hash_json(run["annotations"])
    return run
