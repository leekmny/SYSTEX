import argparse
import json
import sys
from pathlib import Path

from .diagnostics import MAX_BYTES
from .reports import export
from .service import Service, enable_offline


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m systex", description="SYSTEX 설정 진단 및 번들 시험")
    parser.add_argument("--data-dir", help="사용자 전용 실행 이력 디렉터리")
    sub = parser.add_subparsers(dest="action", required=True)
    serve = sub.add_parser("serve", help="로컬 웹 대시보드")
    serve.add_argument("--port", type=int, default=8765)
    diagnose = sub.add_parser("diagnose", help="JSON 설정 스냅샷 진단")
    diagnose.add_argument("file", type=Path)
    fuzz = sub.add_parser("lab", help="교육용 속성 및 상태 시험")
    fuzz.add_argument("target", choices=["parser","policy"])
    fuzz.add_argument("--version", choices=["v1","v2"],default="v1")
    fuzz.add_argument("--seed",type=int,default=42)
    fuzz.add_argument("--cases",type=int,default=96)
    fuzz.add_argument("--seconds",type=float,default=5)
    for name in ("replay","show","stop"):
        sub.add_parser(name).add_argument("id")
    diff = sub.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    model = sub.add_parser("model")
    model.add_argument("id")
    model.add_argument("model",choices=["e2b","e4b"])
    bench = sub.add_parser("benchmark")
    bench.add_argument("ids",nargs="+")
    bench.add_argument("--mode",choices=["equal_time","equal_cases"],default="equal_cases")
    bench.add_argument("--protocol", choices=["all_checks","representative"], default="all_checks",
                       help="모든 검사 또는 자료당 대표 검사 한 개를 모델에 요청합니다.")
    bench.add_argument("--seconds",type=int,default=180)
    sub.add_parser("evaluate")
    sub.add_parser("history")
    report = sub.add_parser("report")
    report.add_argument("id")
    report.add_argument("format",choices=["html","md","json","csv"])
    report.add_argument("--out",type=Path)
    args = parser.parse_args(argv)
    enable_offline()

    if args.action == "serve":
        from .web import create_app
        import uvicorn
        uvicorn.run(create_app(args.data_dir),host="127.0.0.1",port=args.port,access_log=False)
        return 0
    svc = Service(args.data_dir)
    try:
        if args.action == "diagnose":
            with args.file.open("rb") as f:
                result = svc.diagnose(f.read(MAX_BYTES+1))
        elif args.action == "lab":
            result = svc.fuzz(args.target,args.version,args.seed,args.cases,args.seconds)
        elif args.action == "replay":
            result = svc.reproduce(args.id)
        elif args.action == "compare":
            result = svc.compare(args.before,args.after)
        elif args.action == "model":
            result = svc.model(args.id,args.model)
        elif args.action == "benchmark":
            result = svc.benchmark(args.ids,args.mode,args.seconds,protocol=args.protocol)
        elif args.action == "evaluate":
            result = svc.evaluate()
        elif args.action == "history":
            result = svc.store.list()
        elif args.action == "report":
            data, _ = export(svc.store.get(args.id),args.format)
            if args.out:
                with args.out.open("x",encoding="utf-8",newline="") as f:
                    f.write(data)
            else:
                sys.stdout.buffer.write(data.encode("utf-8"))
            return 0
        elif args.action == "stop":
            svc.store.stop(args.id)
            result = svc.store.get(args.id)
        else:
            result = svc.store.get(args.id)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if isinstance(result,dict) and result.get("status") in ("error","interrupted","timeout","unverified","not_run"):
            return 2
        return 0
    except (ValueError, KeyError, OSError) as exc:
        print(str(exc),file=sys.stderr)
        return 1


if __name__ == "__main__":
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
