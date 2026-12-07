"""합성 입력만 사용해 새 증거 디렉터리와 재현 묶음을 만든다."""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from systex.reports import export
from systex.service import EXAMPLES, Service, runtime


def save(path, data):
    with path.open("x", encoding="utf-8", newline="") as f:
        f.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="아직 존재하지 않는 출력 디렉터리")
    parser.add_argument("--seconds", type=float, default=8.0, help="번들 시험당 시간")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    artifacts = {}
    with tempfile.TemporaryDirectory(prefix="systex-demo-") as folder:
        svc = Service(folder)
        def record(name, row):
            if row["status"] != "completed":
                raise RuntimeError(f"{name}: {row['status']}")
            save(args.output / (name+".json"), export(row,"json")[0])
            artifacts[name] = {"id":row["id"],"kind":row["kind"],"output_sha256":row["output_sha256"]}
            return row

        a = record("linux-before",svc.diagnose(EXAMPLES["linux-normal.json"].read_bytes()))
        b = record("linux-after",svc.diagnose(EXAMPLES["linux-mismatch.json"].read_bytes()))
        record("windows",svc.diagnose(EXAMPLES["windows-conflict.json"].read_bytes()))
        record("changes",svc.compare(a["id"],b["id"]))
        record("diagnosis-replay",svc.reproduce(b["id"]))
        for target in ("parser","policy"):
            first = record(target+"-v1",svc.fuzz(target,"v1",42,96,args.seconds))
            second = record(target+"-v2",svc.fuzz(target,"v2",42,96,args.seconds))
            reproduced = record(target+"-replay",svc.reproduce(first["id"]))
            delta = record(target+"-changes",svc.compare(first["id"],second["id"]))
            assert first["payload"]["executed"] == second["payload"]["executed"] == 96
            assert first["payload"]["violations"] > 0 and second["payload"]["violations"] == 0
            assert delta["payload"]["comparable"] and reproduced["payload"]["reproduced"] > 0
        record("evaluation",svc.evaluate())
        for fmt in ("html","md","csv"):
            save(args.output / f"diagnosis.{fmt}", export(b,fmt)[0])
        files = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(args.output.iterdir())}
        save(args.output / "manifest.json", json.dumps({"runtime":runtime(),"runs":artifacts,"files_sha256":files},
                                                      ensure_ascii=False,indent=2))
    print(args.output)


if __name__ == "__main__":
    main()
