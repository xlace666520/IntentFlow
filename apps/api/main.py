"""Local single-user API. Start with python -m uvicorn apps.api.main:app."""
import os
import subprocess
import httpx
from pathlib import Path
from typing import Literal, Annotated
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, SecretStr
from sqlalchemy import select
from intentflow_core.models import database, Project, Artifact, SkillRun, serialize
from intentflow_core.service import Service
from skill_runtime import catalog
from adapters.llm import public_catalog
from adapters.llm.openai_compatible import OpenAICompatibleProvider
from adapters.llm.providers import PROVIDERS

ROOT = Path(__file__).resolve().parents[2]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class NewProject(Strict):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    mode: Literal["blank", "git", "case", "benchmark"] = "blank"
    repository: str = ""
    branch: str = ""
    base_commit: str = "HEAD"
    problem_statement: str = ""
    raw_materials: list = []
    manifest_path: str = ""
    ai_enabled: bool = False
    ai_provider: Literal["bigmodel", "siliconflow"] = "bigmodel"
    ai_model: str = "glm-4-flash-250414"
    api_key: SecretStr | None = None

class EvidenceInput(Strict):
    title: str = Field(min_length=1, max_length=300)
    type: Literal["User Feedback", "Runtime Log", "Metric", "Business Data", "Issue", "Observation", "Interview", "Document", "Manual Observation"]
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

class WorkflowRunInput(Strict):
    mode: Literal["manual", "llm"] | None = None

class AITestInput(Strict):
    provider: Literal["bigmodel", "siliconflow"] = "bigmodel"
    model: str = Field(min_length=1, max_length=200)
    api_key: SecretStr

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

class ExplainInput(Strict):
    verification_id: str

def create_app(url=None, data_root=None, provider_client=None):
    data = Path(data_root or os.environ.get("INTENTFLOW_DATA_DIR", ROOT / ".intentflow-data")).resolve()
    data.mkdir(parents=True, exist_ok=True)
    engine, factory = database(url or os.environ.get("INTENTFLOW_DATABASE_URL", "sqlite:///" + (data / "intentflow.db").as_posix()))
    app = FastAPI(title="IntentFlow", version="1.0.0")
    app.state.engine = engine

    @app.middleware("http")
    async def local_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in {f"http://{request.headers.get('host')}", "http://localhost:5173", "http://127.0.0.1:5173"}:
            return JSONResponse({"detail": "Cross-origin access refused"}, status_code=403)
        if request.headers.get("host", "").split(":")[0] not in {"localhost", "127.0.0.1", "testserver"}:
            return JSONResponse({"detail": "Local host required"}, status_code=403)
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.endswith(".html"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(subprocess.TimeoutExpired)
    async def git_timeout(request, exc):
        return JSONResponse({"detail": "Git operation timed out; check repository size and accessibility"}, status_code=400)

    @app.exception_handler(httpx.HTTPError)
    async def provider_error(request, exc):
        return JSONResponse({"detail": "智能模型服务请求失败，请检查接口密钥、模型名称和网络连接，或改用手工模式。"}, status_code=502)

    def operation(fn):
        with factory.begin() as session:
            return fn(Service(session, data, ROOT))

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": "1.0.0", "ai": "project-configured"}

    @app.get("/api/ai/providers")
    def ai_providers():
        return public_catalog()

    @app.post("/api/ai/test")
    def test_ai(body: AITestInput):
        provider_config = PROVIDERS[body.provider]
        provider = OpenAICompatibleProvider(body.provider, provider_config["endpoint"], body.model,
                                            body.api_key.get_secret_value(), provider_client)
        return provider.test_connection()

    @app.get("/api/skills")
    def skills():
        return catalog()

    @app.get("/api/projects")
    def projects():
        return operation(lambda svc: [serialize(p) for p in svc.s.scalars(select(Project).order_by(Project.created_at))])

    @app.post("/api/projects", status_code=201)
    def add_project(body: NewProject):
        ai = {"enabled": body.ai_enabled, "provider": body.ai_provider, "model": body.ai_model,
              "api_key": body.api_key.get_secret_value() if body.api_key else ""}
        return operation(lambda svc: serialize(svc.create_project(body.name, body.description, body.mode,
            body.repository, branch=body.branch, base_commit=body.base_commit,
            problem_statement=body.problem_statement, raw_materials=body.raw_materials,
            manifest_path=body.manifest_path, ai=ai)))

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

    @app.get("/api/projects/{pid}/workflow")
    def workflow(pid: str):
        return operation(lambda svc: svc.workflow(pid))

    @app.get("/api/projects/{pid}/workflow/{step_id}/input")
    def workflow_input(pid: str, step_id: str):
        return operation(lambda svc: svc.workflow_input(pid, step_id))

    @app.post("/api/projects/{pid}/workflow/{step_id}/runs", status_code=201)
    def workflow_run(pid: str, step_id: str, body: WorkflowRunInput):
        def run(svc):
            provider = svc.project_provider(pid, provider_client) if body.mode == "llm" else None
            return serialize(svc.start_workflow_skill(pid, step_id, body.mode, provider))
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

    @app.get("/api/projects/{pid}/suggestions")
    def suggestions(pid: str):
        return operation(lambda svc: svc.suggestions(pid))

    @app.post("/api/projects/{pid}/runs", status_code=201)
    def start_run(pid: str, body: RunInput):
        def run(svc):
            provider = svc.project_provider(pid, provider_client) if body.mode == "llm" else None
            return serialize(svc.start_skill(pid, body.skill_id, body.sources, body.mode, provider))
        return operation(run)

    @app.post("/api/projects/{pid}/runs/{rid}/review")
    def review(pid: str, rid: str, body: ReviewInput):
        return operation(lambda svc: {"created": svc.review(pid, rid, body.decision, body.output, body.checklist)})

    @app.post("/api/projects/{pid}/evaluation-preview")
    def preview(pid: str, body: RunInput):
        return operation(lambda svc: svc.evaluation_preview(pid, [svc.artifact(pid, s) for s in body.sources]))

    @app.post("/api/projects/{pid}/changes", status_code=201)
    def changes(pid: str, body: ChangeInput):
        return operation(lambda svc: serialize(svc.start_change(pid, body.intent_id, body.branch)))

    @app.post("/api/projects/{pid}/demo/apply-fix")
    def apply_demo_fix(pid: str):
        return operation(lambda svc: svc.apply_demo_fix(pid))

    @app.post("/api/projects/{pid}/changes/{cid}/verify")
    def verify_change(pid: str, cid: str, body: SubmitInput):
        return operation(lambda svc: serialize(svc.submit_change(pid, cid, body.final_commit)))

    @app.post("/api/projects/{pid}/verification/explain")
    def explain(pid: str, body: ExplainInput):
        return operation(lambda svc: svc.explain_verification(pid, body.verification_id,
            svc.project_provider(pid, provider_client)))

    dist = ROOT / "apps" / "web" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app

app = create_app()
