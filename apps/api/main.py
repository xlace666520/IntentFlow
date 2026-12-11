"""Local single-user API. Start with python -m uvicorn apps.api.main:app."""
import os
import subprocess
import threading
import secrets
import httpx
from pathlib import Path
from typing import Literal, Annotated
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, SecretStr
from sqlalchemy import select
from intentflow_core.models import database, Project, Artifact, SkillRun, serialize
from intentflow_core.service import Service, SINGLETON_FORMAL_KINDS
from skill_runtime import catalog
from adapters.llm import SecretStore, public_catalog
from adapters.llm.openai_compatible import OpenAICompatibleProvider
from adapters.llm.providers import PROVIDERS, validate_api_key, validate_endpoint, validate_model
from intentflow_core.versioning import VersionConflict, Versioning
from apps.api.engineering import install_engineering
from intentflow_core.release import VERSION, RELEASE_STAGE
from intentflow_core.projects.deletion import ProjectBusy

ROOT = Path(__file__).resolve().parents[2]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class NewProject(Strict):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    mode: Literal["blank", "git", "case", "property", "benchmark"] = "blank"
    case_id: str = Field(default="",max_length=80)
    case_version: str = Field(default="",max_length=80)
    repository: str = ""
    branch: str = ""
    base_commit: str = "HEAD"
    problem_statement: str = ""
    raw_materials: list = []
    manifest_path: str = ""
    ai_enabled: bool = False
    ai_provider: Literal["bigmodel", "siliconflow", "openai_compatible"] = "bigmodel"
    ai_model: str = "glm-4-flash-250414"
    ai_endpoint: str = ""
    api_key: SecretStr | None = None
    iteration_count: int = Field(default=4, ge=4, le=8)
    iteration_length_weeks: int = Field(default=2, ge=1, le=4)
    iteration_goals: list[str] = Field(default_factory=list, max_length=8)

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

class ProjectDescriptionInput(Strict):
    description: str = Field(min_length=1, max_length=10000)

class RunInput(Strict):
    skill_id: str
    sources: list[str] = []
    mode: Literal["manual", "llm"] = "manual"

class WorkflowRunInput(Strict):
    mode: Literal["manual", "llm"] | None = None

class AITestInput(Strict):
    provider: Literal["bigmodel", "siliconflow", "openai_compatible"] = "bigmodel"
    model: str = Field(min_length=1, max_length=200)
    endpoint: str = ""
    api_key: SecretStr = SecretStr("")

class ProjectAISettings(AITestInput):
    enabled: bool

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

def create_app(url=None, data_root=None, provider_client=None, *, allow_database_migration=None,
               allow_repository_path_repair=None, allow_case_package_imports=None):
    data = Path(data_root or os.environ.get("INTENTFLOW_DATA_DIR", ROOT / ".intentflow-data")).resolve()
    from intentflow_core.startup import configuration
    config = configuration(ROOT, data)
    launcher_selected = (os.environ.get('INTENTFLOW_LAUNCHER_ROOT') == str(ROOT)
                         and os.environ.get('INTENTFLOW_LAUNCHER_DATA_DIR') == str(data))
    if data_root is None and not data.is_relative_to(ROOT) and not launcher_selected:
        raise ValueError("外部数据目录须通过 start-intentflow.cmd -DataDirectory 明确指定")
    data.mkdir(parents=True, exist_ok=True)
    if allow_database_migration is None:
        allow_database_migration = os.environ.get("INTENTFLOW_ALLOW_DATABASE_MIGRATION") == "1"
    engine, factory = database(
        url or ("sqlite:///" + (data / "intentflow.db").as_posix()),
        allow_migration=allow_database_migration,
    )
    app = FastAPI(title="IntentFlow", version=VERSION)
    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        # Pydantic includes the raw request body for missing/extra-field errors.
        # Keep useful field locations while never reflecting submitted secrets.
        errors = [{key: error[key] for key in ('type', 'loc', 'msg') if key in error}
                  for error in exc.errors()]
        return JSONResponse({'detail': errors}, status_code=422)

    app.state.engine = engine
    project_activity_lock = threading.Lock()
    active_requests = {}
    deleting_projects = set()
    launcher_lock = threading.Lock()
    launcher_state = {'active': 0, 'draining': False}
    app.state.launcher_state = launcher_state
    launcher_token = os.environ.get('INTENTFLOW_LAUNCHER_TOKEN', '') if launcher_selected else ''
    launcher_instance = os.environ.get('INTENTFLOW_LAUNCHER_INSTANCE', '') if launcher_selected else ''
    identity = {'root_id': config['root_id'], 'data_id': config['data_id'],
                'instance_id': launcher_instance, 'pid': os.getpid()} if launcher_token and launcher_instance else None

    # Built-in reference copy may be corrected between releases. Refresh only
    # untouched legacy text in pending example drafts; user edits are preserved.
    from intentflow_core.property_case import refresh_legacy_reference_drafts
    app.state.reference_drafts_refreshed = refresh_legacy_reference_drafts(factory)

    # Moving a local data directory can leave stored absolute repository paths stale.
    # Detect that condition on startup, but never rewrite records without explicit consent.
    from intentflow_core.projects import rebase_repository_path, repair_repository_paths
    repair_candidates = 0
    repositories_root = data / "repositories"
    if repositories_root.is_dir():
        with factory() as session:
            for project in session.scalars(select(Project)):
                stored = str(project.repository or "").strip()
                candidate = rebase_repository_path(stored, repositories_root)
                if stored and not Path(stored).is_dir() and candidate is not None and candidate.is_dir():
                    repair_candidates += 1
    if allow_repository_path_repair is None:
        allow_repository_path_repair = os.environ.get("INTENTFLOW_ALLOW_REPOSITORY_PATH_REPAIR") == "1"
    repaired = repair_repository_paths(factory, data) if allow_repository_path_repair else 0
    app.state.repository_paths = {"repair_candidates": repair_candidates, "repaired": repaired,
                                  "automatic_repair": bool(allow_repository_path_repair)}
    if repaired:
        print(f"IntentFlow: repaired {repaired} stale repository path(s) under {data}")

    @app.middleware("http")
    async def local_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in {f"http://{request.headers.get('host')}", "http://localhost:5173", "http://127.0.0.1:5173"}:
            return JSONResponse({"detail": "Cross-origin access refused"}, status_code=403)
        if request.headers.get("host", "").split(":")[0] not in {"localhost", "127.0.0.1", "testserver"}:
            return JSONResponse({"detail": "Local host required"}, status_code=403)
        tracked = request.url.path.startswith('/api/') and request.url.path != '/api/health' and not request.url.path.startswith('/api/launcher/')
        if tracked:
            with launcher_lock:
                if launcher_state['draining']:
                    return JSONResponse({'detail': '服务正在正常退出，请稍后重新连接。'}, status_code=503)
                launcher_state['active'] += 1
        parts = request.url.path.strip("/").split("/")
        pid = parts[2] if len(parts) >= 3 and parts[:2] == ["api", "projects"] else None
        mutating = pid is not None and request.method in {"POST", "PUT", "PATCH", "DELETE"}
        deleting = mutating and request.method == "DELETE" and len(parts) == 3
        if mutating:
            with project_activity_lock:
                if pid in deleting_projects or (deleting and active_requests.get(pid, 0)):
                    if tracked:
                        with launcher_lock:
                            launcher_state['active'] -= 1
                    return JSONResponse({"detail": "项目有操作正在执行，请等待操作结束后重试。"}, status_code=409)
                active_requests[pid] = active_requests.get(pid, 0) + 1
                if deleting:
                    deleting_projects.add(pid)
        try:
            response = await call_next(request)
        finally:
            if tracked:
                with launcher_lock:
                    launcher_state['active'] -= 1
            if mutating:
                with project_activity_lock:
                    active_requests[pid] -= 1
                    if not active_requests[pid]:
                        del active_requests[pid]
                    if deleting:
                        deleting_projects.discard(pid)
        if request.url.path == "/" or request.url.path.endswith(".html"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(ProjectBusy)
    async def project_busy(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(VersionConflict)
    async def version_conflict(request, exc):
        return JSONResponse({"detail": str(exc), "code": "STALE_BASELINE"}, status_code=409)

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
        return {"status": "ok", "application": "IntentFlow", "version": VERSION,
                "release_stage": RELEASE_STAGE, "ai": "project-configured", "engineering_workspace": True,
                "formal_hidden_evaluation": False, "repository_paths": app.state.repository_paths,
                "launcher": identity}

    @app.post('/api/launcher/stop')
    def launcher_stop(request: Request):
        if not identity or not secrets.compare_digest(request.headers.get('x-intentflow-launcher', ''), launcher_token):
            raise HTTPException(403, 'Launcher identity required')
        with launcher_lock:
            if launcher_state['active']:
                raise HTTPException(409, 'Operations are active; restart refused')
            manager = getattr(app.state, 'execution_manager', None)
            if manager:
                with manager.lock:
                    if manager.cancel_flags:
                        raise HTTPException(409, 'Verification jobs are active; restart refused')
            from intentflow_core.models import EngineeringRun
            with factory() as session:
                if session.scalar(select(EngineeringRun.id).where(EngineeringRun.status.in_(['QUEUED', 'RUNNING', 'CANCELLING'])).limit(1)):
                    raise HTTPException(409, 'Verification queue is active; restart refused')
            shutdown = getattr(app.state, 'launcher_shutdown', None)
            if not callable(shutdown):
                raise HTTPException(409, 'This server has no managed shutdown callback')
            launcher_state['draining'] = True
            shutdown()
        return {'status': 'stopping', 'instance_id': launcher_instance}

    @app.get("/api/ai/providers")
    def ai_providers():
        return public_catalog()

    @app.post("/api/ai/test")
    def test_ai(body: AITestInput):
        endpoint = validate_endpoint(body.provider, body.endpoint)
        key = validate_api_key(body.provider, endpoint, body.api_key.get_secret_value())
        provider = OpenAICompatibleProvider(body.provider, endpoint, validate_model(body.model), key, provider_client)
        return provider.test_connection()

    def saved_ai_key(config, provider, endpoint=None):
        if config.get('provider') != provider or not config.get('credential_ref'):
            return ''
        if endpoint is not None:
            try:
                if validate_endpoint(provider, config.get('endpoint', '')) != endpoint:
                    return ''
            except ValueError:
                return ''
        try:
            return SecretStore(data / '.intentflow-secrets').get(config['credential_ref'])
        except (ValueError, OSError):
            return ''

    def public_ai(config):
        provider = config.get('provider', 'bigmodel')
        if provider not in PROVIDERS:
            provider = 'bigmodel'
        result = {'enabled': bool(config.get('enabled')), 'provider': provider,
                  'model': config.get('model') or PROVIDERS[provider]['default_model'],
                  'has_key': bool(saved_ai_key(config, provider))}
        if provider == 'openai_compatible':
            result['endpoint'] = config.get('endpoint', '')
        return result

    @app.get('/api/projects/{pid}/ai')
    def project_ai(pid: str):
        return operation(lambda svc: public_ai(svc.project(pid).details.get('ai') or {}))

    @app.put('/api/projects/{pid}/ai')
    def save_project_ai(pid: str, body: ProjectAISettings):
        new_ref = None
        store = SecretStore(data / '.intentflow-secrets')
        try:
            with factory.begin() as session:
                project = Service(session, data, ROOT).project(pid)
                old = project.details.get('ai') or {}
                model = validate_model(body.model)
                key = body.api_key.get_secret_value().strip()
                # Pausing an unchanged legacy endpoint must remain possible.
                unchanged = (body.provider == old.get('provider') and
                             body.endpoint == old.get('endpoint', '') and model == old.get('model'))
                if not body.enabled and unchanged and not key:
                    config = {**old, 'enabled': False}
                else:
                    endpoint = validate_endpoint(body.provider, body.endpoint)
                    config = {'enabled': body.enabled, 'provider': body.provider, 'model': model,
                              'endpoint': endpoint if body.provider == 'openai_compatible' else ''}
                    existing = saved_ai_key(old, body.provider, endpoint)
                    if key:
                        key = validate_api_key(body.provider, endpoint, key)
                        new_ref = store.put(key)
                        config.update(credential_ref=new_ref, masked='********')
                    elif existing:
                        if body.enabled:
                            validate_api_key(body.provider, endpoint, existing)
                        config.update(credential_ref=old['credential_ref'], masked='********')
                    elif body.enabled:
                        raise ValueError('启用 AI 前请为所选服务商和地址填写有效接口密钥。')
                project.details = {**project.details, 'ai': config}
                result = public_ai(config)
            return result
        except Exception:
            if new_ref:
                store.discard(new_ref)
            raise

    @app.post('/api/projects/{pid}/ai/test')
    def test_project_ai(pid: str, body: AITestInput):
        config = operation(lambda svc: svc.project(pid).details.get('ai') or {})
        endpoint = validate_endpoint(body.provider, body.endpoint)
        key = body.api_key.get_secret_value().strip() or saved_ai_key(config, body.provider, endpoint)
        key = validate_api_key(body.provider, endpoint, key)
        provider = OpenAICompatibleProvider(body.provider, endpoint, validate_model(body.model), key, provider_client)
        return provider.test_connection()

    @app.get("/api/skills")
    def skills():
        return catalog()

    @app.get("/api/projects")
    def projects():
        return operation(lambda svc: [serialize(p) for p in svc.s.scalars(select(Project).order_by(Project.created_at))])

    @app.post("/api/projects", status_code=201)
    def add_project(body: NewProject):
        ai = {"enabled": body.ai_enabled, "provider": body.ai_provider, "model": body.ai_model, "endpoint": body.ai_endpoint,
              "api_key": body.api_key.get_secret_value() if body.api_key else ""}
        if body.case_id or body.case_version:
            from intentflow_core.case_adapter import ADAPTER_REGISTRY
            from intentflow_core.case_packages import CasePackageStore, binding, builtin_binding
            adapter = ADAPTER_REGISTRY.get(body.case_id)
            if body.mode != 'case' or not adapter:
                raise ValueError('请选择已登记的教学案例')
            def create_bound(svc):
                builtin = builtin_binding(ROOT,body.case_id)
                selected = builtin
                if body.case_version and body.case_version != builtin['case_version']:
                    package, _ = CasePackageStore(data).find(body.case_id,body.case_version)
                    selected = binding(package,'imported')
                return serialize(adapter.create_case_project(svc,body.name,body.description,ai,
                    {'length_weeks':body.iteration_length_weeks},resource_binding=selected))
            return operation(create_bound)
        return operation(lambda svc: serialize(svc.create_project(body.name, body.description, body.mode,
            body.repository, branch=body.branch, base_commit=body.base_commit,
            problem_statement=body.problem_statement, raw_materials=body.raw_materials,
            manifest_path=body.manifest_path, ai=ai, iteration_count=body.iteration_count,
            iteration_length_weeks=body.iteration_length_weeks,
            iteration_goals=body.iteration_goals)))

    @app.get("/api/projects/{pid}/context")
    def project_context(pid: str):
        return operation(lambda svc: svc.project_context(pid))

    @app.patch("/api/projects/{pid}")
    def update_project(pid: str, body: ProjectDescriptionInput):
        return operation(lambda svc: serialize(svc.update_project_description(pid, body.description)))

    @app.delete("/api/projects/{pid}")
    def delete_project(pid: str):
        def run(svc):
            result = svc.delete_project(pid)
            if result is None:
                raise HTTPException(status_code=404, detail="项目不存在或已被删除。")
            return result
        return operation(run)

    @app.post("/api/projects/{pid}/repository")
    def link_repository(pid: str, body: RepositoryInput):
        return operation(lambda svc: serialize(svc.link_repository(pid, body.repository)))

    @app.get("/api/projects/{pid}/artifacts")
    def artifacts(pid: str):
        def run(svc):
            svc.project(pid)
            current = {o.id for o in Versioning(svc.s).current_artifacts(pid)}
            items = list(svc.s.scalars(select(Artifact).where(Artifact.project_id == pid)
                                       .order_by(Artifact.created_at, Artifact.id)))
            from intentflow_core.teaching import visible
            items = [item for item in items if visible(svc.project(pid), item)]
            active = {}
            for item in items:
                if (item.id in current and item.kind in SINGLETON_FORMAL_KINDS
                        and item.status == "CONFIRMED"):
                    active[(item.workflow_step, item.kind)] = item.id
            return [{**serialize(item), "current_iteration": item.id in current,
                     "current_result": item.kind not in SINGLETON_FORMAL_KINDS or
                     active.get((item.workflow_step, item.kind)) == item.id}
                    for item in items]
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
            selected = body.mode or ("llm" if svc.project(pid).details.get("ai", {}).get("enabled") else "manual")
            provider = svc.project_provider(pid, provider_client) if selected == "llm" else None
            return serialize(svc.start_workflow_skill(pid, step_id, selected, provider, defer=True)), provider
        return generate_outside_transaction(pid, run)

    def generate_outside_transaction(pid, prepare):
        item, provider = operation(prepare)
        if item["mode"] != "llm":
            return item
        try:
            from skill_runtime import load
            response = provider.suggest(load(item["skill_id"]), item["inputs"])
            return operation(lambda svc: serialize(svc.complete_suggestion(pid, item["id"], response, provider)))
        except Exception as exc:
            with factory.begin() as s:
                pending = s.get(SkillRun, item["id"])
                if pending and pending.status == "GENERATING":
                    pending.status = "ERROR"
                    attempts=getattr(provider,"attempts",[])
                    pending.inputs={**pending.inputs,"generation_attempts":attempts,"generation_error":str(exc)[:1000]}
                    if attempts and isinstance(attempts[-1].get("output"),dict):pending.suggestion=attempts[-1]["output"]
            raise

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
        def read(svc):
            from intentflow_core.teaching import is_teaching_case, round_number
            p = svc.project(pid)
            return [serialize(r) for r in svc.s.scalars(select(SkillRun).where(SkillRun.project_id == pid))
                if not is_teaching_case(p) or r.inputs.get("project_context", {}).get("project", {}).get("details", {}).get("teaching_round") == round_number(p)]
        return operation(read)

    @app.get("/api/projects/{pid}/suggestions")
    def suggestions(pid: str):
        return operation(lambda svc: svc.suggestions(pid))

    @app.post("/api/projects/{pid}/runs", status_code=201)
    def start_run(pid: str, body: RunInput):
        def run(svc):
            provider = svc.project_provider(pid, provider_client) if body.mode == "llm" else None
            return serialize(svc.start_skill(pid, body.skill_id, body.sources, body.mode, provider, defer=True)), provider
        return generate_outside_transaction(pid, run)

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
        prepared = operation(lambda svc: svc.prepare_change(pid, cid, body.final_commit))
        try:
            from adapters.git import verify
            result = verify(prepared["repository"], prepared["baseline_commit"], prepared["final_commit"], prepared["contract"])
            return operation(lambda svc: serialize(svc.complete_change(pid, cid, prepared, result)))
        except Exception:
            with factory.begin() as s:
                change = s.get(Artifact, cid)
                if change and change.data.get("status") == "VERIFYING":
                    change.data = {**change.data, "status": "OPEN"}
            raise

    @app.post("/api/projects/{pid}/verification/explain")
    def explain(pid: str, body: ExplainInput):
        return operation(lambda svc: svc.explain_verification(pid, body.verification_id,
            svc.project_provider(pid, provider_client)))

    install_engineering(app, factory, data, ROOT)
    from apps.api.property_case import install_property_case
    install_property_case(app, factory, data, ROOT)
    from apps.api.learning import install_learning
    install_learning(app, factory)
    from apps.api.teaching import install_teaching
    install_teaching(app, factory, data, ROOT)
    from apps.api.candidate_drafts import install_candidate_drafts
    install_candidate_drafts(app, factory, data, ROOT)
    from apps.api.code_changes import install_code_changes
    install_code_changes(app, factory, data, ROOT)
    from apps.api.learning_support import install_learning_support
    install_learning_support(app, factory, data, ROOT)
    from apps.api.evidence_protocol import install_evidence_protocol
    install_evidence_protocol(app, factory, data, ROOT, provider_client)
    from apps.api.teaching_events import install_teaching_events
    install_teaching_events(app, factory, data, ROOT)
    from apps.api.independent_tasks import install_independent_tasks
    install_independent_tasks(app, factory, data, ROOT)
    from apps.api.case_packages import install_case_packages
    if allow_case_package_imports is None:
        allow_case_package_imports = bool(identity)
    install_case_packages(app, data, ROOT, allow_case_package_imports)
    from apps.api.case_upgrades import install_case_upgrades
    install_case_upgrades(app, factory, data, ROOT)
    dist = ROOT / "apps" / "web" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app

class LazyApplication:
    """Delay local database and directory creation until the ASGI server actually starts."""

    def __init__(self, factory=create_app):
        self._factory = factory
        self._app = None
        self._lock = threading.Lock()

    def _get(self):
        if self._app is None:
            with self._lock:
                if self._app is None:
                    self._app = self._factory()
        return self._app

    async def __call__(self, scope, receive, send):
        await self._get()(scope, receive, send)


app = LazyApplication()
