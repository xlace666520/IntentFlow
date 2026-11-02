"""V1.0 contracts, security boundaries, and AI candidate lifecycle."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from apps.api.main import create_app
from adapters.llm.openai_compatible import OpenAICompatibleProvider
from intentflow_core.models import Artifact


CONTEXT = {
    "stakeholders": ["operator"], "system_boundary": "repository task",
    "core_modules": ["core"], "business_objects": ["task"],
    "repository_structure": ["app.py"], "workflow": "inspect, change, verify",
    "constraints": ["preserve tests"], "unknown_questions": ["runtime environment"],
}


def test_provider_ignores_extra_schema_metadata_but_reports_it():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {
            "content": json.dumps({"title": "候选", "required": ["title"]})}}]})
    provider = OpenAICompatibleProvider("bigmodel", "https://example.invalid/chat", "test-model", "test-key",
                                        httpx.Client(transport=httpx.MockTransport(handler)))
    output, rationale = provider.suggest({"instructions": "", "output_schema": {
        "properties": {"title": {"type": "string"}}}}, {"sources": []})
    assert output == {"title": "候选"}
    assert "required" in rationale


def test_provider_retries_invalid_candidate_before_returning():
    calls = []
    def handler(request):
        calls.append(request)
        output = {"title": 42} if len(calls) == 1 else {"title": "已修正"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(output)}}]})
    provider = OpenAICompatibleProvider("bigmodel", "https://example.invalid/chat", "test-model", "test-key",
                                        httpx.Client(transport=httpx.MockTransport(handler)))
    output, rationale = provider.suggest({"instructions": "", "output_schema": {
        "properties": {"title": {"type": "string"}}, "required": ["title"]}}, {"sources": []})
    assert output == {"title": "已修正"}
    assert len(calls) == 2
    assert "重新生成 1 次" in rationale


def git(root: Path, *args: str):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def repo(root: Path):
    root.mkdir()
    (root / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "README.md").write_text("# Sample\n", encoding="utf-8")
    git(root, "init", "-b", "main"); git(root, "add", ".")
    git(root, "-c", "user.name=Test", "-c", "user.email=test@local", "commit", "-m", "base")


def mock_client():
    def handler(request: httpx.Request):
        body = json.loads(request.content)
        output = {"connection": "ok"} if len(body["messages"]) > 1 and "Return exactly" in body["messages"][1]["content"] else CONTEXT
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(output)}}]})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_eight_step_contract_and_automatic_inputs(tmp_path):
    with TestClient(create_app("sqlite:///" + (tmp_path / "db.sqlite").as_posix(), tmp_path / "data")) as client:
        p = client.post("/api/projects", json={"name": "Blank", "description": "A real project"}).json()
        state = client.get(f"/api/projects/{p['id']}/workflow").json()
        assert len(state["steps"]) == 8
        assert all({"required_input", "optional_input", "skill", "ai_context", "candidate_output",
                    "confirmed_output", "entry_gate", "exit_gate", "next_action"} <= set(s) for s in state["steps"])
        assembled = client.get(f"/api/projects/{p['id']}/workflow/project-context/input").json()
        assert assembled["ready"] and assembled["sources"] == []
        run = client.post(f"/api/projects/{p['id']}/workflow/project-context/runs", json={"mode": "manual"}).json()
        assert run["sources"] == [] and run["workflow_step"] == "project-context"


def test_repeated_confirmation_keeps_one_current_result_and_preserves_history(tmp_path):
    with TestClient(create_app("sqlite:///" + (tmp_path / "db.sqlite").as_posix(), tmp_path / "data")) as client:
        project = client.post("/api/projects", json={"name": "Repeat", "description": "A real project"}).json()
        base = f"/api/projects/{project['id']}"

        def confirm(output):
            run = client.post(base + "/workflow/project-context/runs", json={"mode": "manual"}).json()
            response = client.post(base + f"/runs/{run['id']}/review", json={
                "decision": "accept", "output": output, "checklist": [True] * 3,
            })
            assert response.status_code == 200, response.text

        confirm(CONTEXT)
        confirm(CONTEXT)
        artifacts = client.get(base + "/artifacts").json()
        contexts = [item for item in artifacts if item["kind"] == "Context"]
        assert len(contexts) == 2
        assert [item["status"] for item in contexts].count("CONFIRMED") == 1
        assert [item["status"] for item in contexts].count("SUPERSEDED") == 1
        assert [item["current_result"] for item in contexts].count(True) == 1

        confirm({**CONTEXT, "system_boundary": "changed boundary"})
        contexts = [item for item in client.get(base + "/artifacts").json() if item["kind"] == "Context"]
        assert len(contexts) == 3
        assert [item["status"] for item in contexts].count("CONFIRMED") == 1
        assert [item["status"] for item in contexts].count("SUPERSEDED") == 2
        assert [item["current_result"] for item in contexts].count(True) == 1


def test_ai_secret_never_enters_api_or_formal_data(tmp_path):
    key = "sk-secret-never-return-this"
    app = create_app("sqlite:///" + (tmp_path / "db.sqlite").as_posix(), tmp_path / "data", mock_client())
    with TestClient(app) as client:
        tested = client.post("/api/ai/test", json={"model": "glm-4-flash-250414", "api_key": key})
        assert tested.status_code == 200 and key not in tested.text
        p_response = client.post("/api/projects", json={"name": "AI", "description": "Analyze this project",
            "ai_enabled": True, "ai_model": "glm-4-flash-250414", "api_key": key})
        assert p_response.status_code == 201 and key not in p_response.text
        assert p_response.json()["details"]["ai"]["provider"] == "bigmodel"
        pid = p_response.json()["id"]
        run = client.post(f"/api/projects/{pid}/workflow/project-context/runs", json={"mode": "llm"})
        assert run.status_code == 201 and key not in run.text, run.text
        assert client.get(f"/api/projects/{pid}/artifacts").json() == []
        suggestions = client.get(f"/api/projects/{pid}/suggestions").json()
        assert suggestions[0]["status"] == "GENERATED" and suggestions[0]["output"] == CONTEXT
        accepted = client.post(f"/api/projects/{pid}/runs/{run.json()['id']}/review",
            json={"decision": "accept", "output": {**CONTEXT, "system_boundary": "human edited"}, "checklist": [True]*3})
        assert accepted.status_code == 200
        assert client.get(f"/api/projects/{pid}/suggestions").json()[0]["status"] == "EDITED"
        assert client.get(f"/api/projects/{pid}/artifacts").json()[0]["kind"] == "Context"
        all_api = json.dumps(client.get("/api/projects").json()) + json.dumps(client.get(f"/api/projects/{pid}/runs").json())
        assert key not in all_api
    database_bytes = (tmp_path / "db.sqlite").read_bytes()
    assert key.encode() not in database_bytes
    secret_files = list((tmp_path / "data" / ".intentflow-secrets").glob("*.key"))
    assert len(secret_files) == 1 and secret_files[0].read_text() == key


def test_benchmark_evaluation_only_is_not_visible(tmp_path):
    source = tmp_path / "source"; repo(source)
    gold = "SUPER_SECRET_GOLD_PATCH"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "dataset_name": "demo", "instance_id": "case-1", "project_name": "Benchmark",
        "repo_url": str(source), "base_commit": "HEAD", "language": "Python",
        "task_type": "bugfix", "problem_statement": "VALUE should be 2", "setup_command": [],
        "test_command": ["{python}", "-c", "import app; assert app.VALUE == 2"],
        "raw_materials": [{"title": "Issue", "type": "Issue", "content": "Observed VALUE=1"}],
        "evaluation_only": {"gold_patch": gold, "hidden_tests": "assert VALUE == 2"},
    }), encoding="utf-8")
    with TestClient(create_app("sqlite:///" + (tmp_path / "db.sqlite").as_posix(), tmp_path / "data")) as client:
        response = client.post("/api/projects", json={"name": "Imported", "mode": "benchmark", "manifest_path": str(manifest)})
        assert response.status_code == 201, response.text
        pid = response.json()["id"]
        visible = response.text + client.get(f"/api/projects/{pid}/context").text + client.get(f"/api/projects/{pid}/artifacts").text
        assert gold not in visible and "gold_patch" not in visible and "hidden_tests" not in visible
        details = response.json()["details"]
        assert details["dataset_name"] == "demo" and details["instance_id"] == "case-1"
        assert details["evaluation_metadata"]["available"] is True
    hidden = next((tmp_path / "data" / "evaluation-only").glob("*.json"))
    assert gold in hidden.read_text(encoding="utf-8")


def test_verification_has_four_deterministic_levels(tmp_path):
    source = tmp_path / "repo"; repo(source)
    from adapters.git import verify
    contract = {"allowed_scope": ["app.py"], "protected_scope": ["README.md"],
        "protected_behavior": ["imports"], "invariants": ["VALUE is numeric"],
        "acceptance_criteria": ["VALUE equals one"],
        "preservation_tests": [["{python}", "-c", "import app"]],
        "invariant_tests": [["{python}", "-c", "import app; assert isinstance(app.VALUE,int)"]],
        "acceptance_tests": [["{python}", "-c", "import app; assert app.VALUE == 1"]]}
    result = verify(source, "HEAD", "HEAD", contract)
    assert result["status"] == "PASS"
    assert {row["level"] for row in result["evidence_matrix"]} == {"L1", "L2", "L3", "L4"}
    assert all(row["result"] == "PASS" for row in result["evidence_matrix"])


def test_built_in_demo_can_apply_guided_fix(tmp_path):
    app = create_app("sqlite:///" + (tmp_path / "db.sqlite").as_posix(), tmp_path / "data")
    with TestClient(app) as client:
        created = client.post("/api/projects", json={"name": "Guided demo", "mode": "case"})
        assert created.status_code == 201, created.text
        project = created.json()
        source = Path(project["repository"])
        before = git(source, "rev-parse", "HEAD")
        with Session(app.state.engine) as session:
            session.add(Artifact(project_id=project["id"], kind="ChangeRecord", title="软件变更",
                data={"baseline_commit": before, "branch": "", "status": "OPEN"},
                sources=[], workflow_step="software-change"))
            session.commit()
        applied = client.post(f"/api/projects/{project['id']}/demo/apply-fix")
        assert applied.status_code == 200, applied.text
        assert applied.json()["changed"] is True and applied.json()["commit"] != before
        assert "self._lock = threading.Lock()" in (source / "enrollment.py").read_text(encoding="utf-8")
        repeated = client.post(f"/api/projects/{project['id']}/demo/apply-fix")
        assert repeated.status_code == 200 and repeated.json()["changed"] is False
