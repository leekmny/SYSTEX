from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .diagnostics import MAX_BYTES
from .reports import export
from .service import EXAMPLES, Service, enable_offline, runtime


class Params(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class LabParams(Params):
    target: Literal["parser","policy"] = "parser"
    version: Literal["v1","v2"] = "v1"
    seed: int = Field(default=42, ge=0, le=4294967295)
    cases: int = Field(default=96, ge=1, le=2048)
    seconds: float = Field(default=5, gt=0, le=30)


RunID = str


class Pair(Params):
    before: RunID
    after: RunID


class Benchmark(Params):
    ids: list[RunID] = Field(min_length=1, max_length=32)
    mode: Literal["equal_cases","equal_time"] = "equal_cases"
    protocol: Literal["all_checks","representative"] = "all_checks"
    seconds: int = Field(default=180, ge=1, le=3600)


class BodyLimit:
    """Cap actual bytes, including chunked JSON, before a parser allocates its body."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        origin = headers.get(b"origin")
        if origin and urlsplit(origin.decode("latin1")).netloc != headers.get(b"host",b"").decode("latin1"):
            return await JSONResponse({"detail":"로컬 화면에서 다시 요청하세요."},403)(scope,receive,send)
        if headers.get(b"sec-fetch-site") == b"cross-site":
            return await JSONResponse({"detail":"다른 사이트에서 보낸 요청입니다."},403)(scope,receive,send)
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            body.extend(event.get("body", b""))
            if len(body) > MAX_BYTES:
                return await JSONResponse({"detail":"요청 본문은 64 KiB 이하여야 합니다."},413)(scope,receive,send)
            if not event.get("more_body"):
                break
        if body and headers.get(b"content-type",b"").split(b";")[0].strip() != b"application/json":
            return await JSONResponse({"detail":"application/json 형식을 사용하세요."},415)(scope,receive,send)
        delivered = False
        async def buffered():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type":"http.request","body":bytes(body),"more_body":False}
        return await self.app(scope,buffered,send)


def create_app(directory=None):
    enable_offline()
    app = FastAPI(title="SYSTEX", docs_url=None, redoc_url=None, openapi_url=None)
    svc = Service(directory)
    static = Path(__file__).with_name("static")
    app.add_middleware(BodyLimit)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost","127.0.0.1","[::1]"])

    @app.exception_handler(ValueError)
    async def invalid(_, exc):
        return JSONResponse({"detail":str(exc)},400)

    @app.exception_handler(RequestValidationError)
    async def invalid_params(_, exc):
        return JSONResponse({"detail":"입력 항목 또는 값의 범위를 확인하세요."},422)

    @app.exception_handler(KeyError)
    async def missing(_, exc):
        return JSONResponse({"detail":"기록을 찾을 수 없습니다."},404)

    @app.get("/")
    def home():
        return FileResponse(static/"index.html", headers={
            "Content-Security-Policy":"default-src 'self'; script-src 'self'; connect-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options":"nosniff"})

    @app.get("/static/{filename}")
    @app.get("/assets/{filename}")
    def asset(filename: str):
        if filename not in ("app.js","style.css"):
            raise HTTPException(404)
        return FileResponse(static/filename)

    @app.get("/api/status")
    def status():
        return runtime()

    @app.get("/api/runs")
    def runs(offset:int=Query(0,ge=0),limit:int=Query(200,ge=1,le=500)):
        return svc.store.list(limit,offset)

    @app.get("/api/runs/{run_id}")
    def run(run_id:str):
        return svc.store.get(run_id)

    @app.get("/api/examples")
    def samples():
        return list(EXAMPLES)

    @app.post("/api/examples/{name}")
    def sample(name:str):
        if name not in EXAMPLES:
            raise HTTPException(404)
        return svc.diagnose(EXAMPLES[name].read_bytes())

    @app.post("/api/diagnose")
    async def diagnose(request:Request):
        return svc.diagnose(await request.body())

    @app.post("/api/lab")
    def start(params:LabParams):
        return svc.fuzz(**params.model_dump(), background=True)

    @app.post("/api/runs/{run_id}/stop")
    def stop(run_id:str):
        if svc.store.get(run_id)["kind"] != "lab":
            raise ValueError("번들 시험 기록을 선택하세요.")
        svc.store.stop(run_id)
        return svc.store.get(run_id)

    @app.post("/api/runs/{run_id}/replay")
    def reproduce(run_id:str):
        return svc.reproduce(run_id)

    @app.post("/api/compare")
    def compare(params:Pair):
        return svc.compare(params.before, params.after)

    @app.post("/api/runs/{run_id}/model/{model}")
    def analyze(run_id:str,model:Literal["e2b","e4b"]):
        return svc.model(run_id,model,background=True)

    @app.post("/api/benchmark")
    def bench(params:Benchmark):
        return svc.benchmark(**params.model_dump(), background=True)

    @app.post("/api/evaluate")
    def evaluate():
        return svc.evaluate()

    @app.get("/api/runs/{run_id}/report/{fmt}")
    def report(run_id:str,fmt:Literal["html","md","csv","json"]):
        record = svc.store.get(run_id)
        data, mime = export(record,fmt)
        return Response(data,media_type=mime,headers={"Content-Disposition":f'attachment; filename="systex-{record["id"]}.{fmt}"',
                                                     "X-Content-Type-Options":"nosniff"})
    return app
