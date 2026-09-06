"""Local single-user API. Start with python -m uvicorn apps.api.main:app."""
import os
import subprocess
import httpx
from pathlib import Path
from typing import Literal, Annotated
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from intentflow_core.models import database, Project, Artifact, SkillRun, serialize
from intentflow_core.service import Service
from skill_runtime import catalog
from adapters.llm import JsonSuggestionProvider

ROOT = Path(__file__).resolve().parents[2]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class NewProject(Strict):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    mode: Literal["blank", "git", "case"] = "blank"
    repository: str = ""

class EvidenceInput(Strict):
    title: str = Field(min_length=1, max_length=300)
    type: Literal["User Feedback", "Runtime Log", "Metric", "Business Data", "Interview", "Document", "Manual Observation"]
    content: str = Field(min_length=1, max_length=100000)

class RuntimeInput(Strict):
    title: str = Field(min_length=1)
    verification_id: str
    content: str = Field(min_length=1)
    metrics: dict[str, Annotated[float, Field(strict=True, allow_inf_nan=False)]]

class RepositoryInput(Strict):
    repository: str = Field(min_length=1)

class RunInput(Strict):
    skill_id: str
    sources: list[str] = []
    mode: Literal["manual", "llm"] = "manual"

class ReviewInput(Strict):
    decision: Literal["accept", "reject"]
    output: dict
    checklist: list[bool] = []

class ChangeInput(Strict):
    intent_id: str
    branch: str = ""

class SubmitInput(Strict):
    final_commit: str = "HEAD"
    execute_tests: Literal[True]

def create_app(url=None, data_root=None):
    data = Path(data_root or os.environ.get("INTENTFLOW_DATA_DIR", ROOT / ".intentflow-data")).resolve()
    data.mkdir(parents=True, exist_ok=True)
    engine, factory = database(url or os.environ.get("INTENTFLOW_DATABASE_URL", "sqlite:///" + (data / "intentflow.db").as_posix()))
    app = FastAPI(title="IntentFlow", version="0.2.0")
    app.state.engine = engine

    @app.middleware("http")
    async def local_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in {f"http://{request.headers.get('host')}", "http://localhost:5173", "http://127.0.0.1:5173"}:
            return JSONResponse({"detail": "Cross-origin access refused"}, status_code=403)
        if request.headers.get("host", "").split(":")[0] not in {"localhost", "127.0.0.1", "testserver"}:
            return JSONResponse({"detail": "Local host required"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(subprocess.TimeoutExpired)
    async def git_timeout(request, exc):
        return JSONResponse({"detail": "Git operation timed out; check repository size and accessibility"}, status_code=400)

    @app.exception_handler(httpx.HTTPError)
    async def provider_error(request, exc):
        return JSONResponse({"detail": "Optional LLM provider request failed. Check server-side configuration or use manual mode."}, status_code=502)

    def operation(fn):
        with factory.begin() as session:
            return fn(Service(session, data, ROOT))

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": "0.2.0", "llm_enabled": JsonSuggestionProvider().enabled}

    @app.get("/api/skills")
    def skills():
        return catalog()

    @app.get("/api/projects")
    def projects():
        return operation(lambda svc: [serialize(p) for p in svc.s.scalars(select(Project).order_by(Project.created_at))])

    @app.post("/api/projects", status_code=201)
    def add_project(body: NewProject):
        return operation(lambda svc: serialize(svc.create_project(body.name, body.description, body.mode, body.repository)))

    @app.get("/api/projects/{pid}/context")
    def project_context(pid: str):
        return operation(lambda svc: svc.project_context(pid))

    @app.post("/api/projects/{pid}/repository")
    def link_repository(pid: str, body: RepositoryInput):
        return operation(lambda svc: serialize(svc.link_repository(pid, body.repository)))

    @app.get("/api/projects/{pid}/artifacts")
    def artifacts(pid: str):
        def run(svc):
            svc.project(pid)
            return [serialize(o) for o in svc.s.scalars(select(Artifact).where(Artifact.project_id == pid).order_by(Artifact.created_at))]
        return operation(run)

    @app.get("/api/projects/{pid}/traceability")
    def trace(pid: str):
        objs = artifacts(pid)
        return {"nodes": objs, "edges": [{"from": s, "to": o["id"]} for o in objs for s in o["sources"]]}

    @app.post("/api/projects/{pid}/evidence", status_code=201)
    def evidence(pid: str, body: EvidenceInput):
        return operation(lambda svc: serialize(svc.put(pid, "Evidence", body.title, body.model_dump())))

    @app.post("/api/projects/{pid}/runtime", status_code=201)
    def runtime(pid: str, body: RuntimeInput):
        def run(svc):
            svc.artifact(pid, body.verification_id, "Verification")
            return serialize(svc.put(pid, "RuntimeEvidence", body.title, body.model_dump(), [body.verification_id]))
        return operation(run)

    @app.get("/api/projects/{pid}/runs")
    def runs(pid: str):
        return operation(lambda svc: [serialize(r) for r in svc.s.scalars(select(SkillRun).where(SkillRun.project_id == pid))])

    @app.post("/api/projects/{pid}/runs", status_code=201)
    def start_run(pid: str, body: RunInput):
        provider = JsonSuggestionProvider()
        return operation(lambda svc: serialize(svc.start_skill(pid, body.skill_id, body.sources, body.mode, provider if provider.enabled else None)))

    @app.post("/api/projects/{pid}/runs/{rid}/review")
    def review(pid: str, rid: str, body: ReviewInput):
        return operation(lambda svc: {"created": svc.review(pid, rid, body.decision, body.output, body.checklist)})

    @app.post("/api/projects/{pid}/evaluation-preview")
    def preview(pid: str, body: RunInput):
        return operation(lambda svc: svc.evaluation_preview(pid, [svc.artifact(pid, s) for s in body.sources]))

    @app.post("/api/projects/{pid}/changes", status_code=201)
    def changes(pid: str, body: ChangeInput):
        return operation(lambda svc: serialize(svc.start_change(pid, body.intent_id, body.branch)))

    @app.post("/api/projects/{pid}/changes/{cid}/verify")
    def verify_change(pid: str, cid: str, body: SubmitInput):
        return operation(lambda svc: serialize(svc.submit_change(pid, cid, body.final_commit)))

    dist = ROOT / "apps" / "web" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app

app = create_app()
