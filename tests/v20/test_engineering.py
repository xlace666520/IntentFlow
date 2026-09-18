"""Real Git snapshots and subprocess evidence, not mocked test verdicts."""
import json
import threading
import time
from pathlib import Path

import pytest

from adapters.execution import bounded_run, execute
from adapters.git import git, commit
from intentflow_core.architecture import inspect_source
from intentflow_core.negotiation import solve, satisfies
from tests.v20.test_foundation import client, project, workspace, change


def post(client, pid, path, **body):
    response = client.post(f"/api/projects/{pid}/engineering" + path, json=body)
    assert response.status_code < 300, response.text
    return response.json()


def confirm(client, pid, changes):
    return post(client, pid, "/confirm", expected_baseline_id=workspace(client, pid)["baseline_id"],
                confirmed=True, title="人工审阅修改", changes=changes)


def new_case(client, domain="campus"):
    response = client.post("/api/engineering/cases", json={"domain": domain, "confirmed": True})
    assert response.status_code == 201, response.text
    return response.json()


def run_and_wait(client, pid):
    run = post(client, pid, "/runs", expected_baseline_id=workspace(client, pid)["baseline_id"],
        confirmed=True, trusted_project=True, full=True, request_id=str(time.monotonic_ns()))
    until = time.monotonic() + 30
    while time.monotonic() < until:
        evidence = client.get(f"/api/projects/{pid}/engineering/evidence").json()
        job = next(r for r in evidence["runs"] if r["id"] == run["id"])
        if job["status"] not in {"QUEUED", "RUNNING", "CANCELLING"}:
            return evidence, job
        time.sleep(.05)
    pytest.fail("运行未在验收时限内结束")


@pytest.mark.parametrize("domain", ["campus", "inventory", "reservation"])
def test_real_example_evidence_and_rule_change(client, domain):
    p = new_case(client, domain)
    pid = p["id"]
    evidence, run = run_and_wait(client, pid)
    assert run["status"] == "SUCCEEDED", run
    assert evidence["baseline_supported"], evidence
    assert evidence["architecture"]["status"] == "PASS"
    rule = next(o for o in workspace(client, pid)["objects"] if o["kind"] == "RULE")
    confirm(client, pid, [{"id": rule["id"], "kind": "RULE", "title": rule["title"],
        "content": {**rule["content"], "capacity": rule["content"]["capacity"] + 1}}])
    evidence = client.get(f"/api/projects/{pid}/engineering/evidence").json()
    assert not evidence["baseline_supported"]
    assert evidence["conclusions"][0]["status"] == "STALE"
    plan = client.get(f"/api/projects/{pid}/engineering/impact").json()
    assert plan["tests"] and plan["test_mapping_gaps"]
    stale = client.post(f"/api/projects/{pid}/engineering/runs", json={
        "expected_baseline_id": workspace(client, pid)["baseline_id"], "confirmed": True,
        "trusted_project": True, "full": True, "request_id": "stale-mapping-request"})
    assert stale.status_code == 409
    test = next(o for o in workspace(client, pid)["objects"] if o["kind"] == "TEST")
    confirm(client, pid, [{k: test[k] for k in ("id", "kind", "title", "content")}])
    evidence, _ = run_and_wait(client, pid)
    assert evidence["baseline_supported"]
    assert len(evidence["runs"]) == 2  # The stale attempt was not queued.
    # A local uncommitted edit cannot inherit evidence for the pinned snapshot.
    path = Path(p["repository"]) / test["content"]["path"]
    path.write_text(path.read_text(encoding="utf-8") + "\n# external edit\n", encoding="utf-8")
    assert not client.get(f"/api/projects/{pid}/engineering/evidence").json()["baseline_supported"]


def test_explicit_native_consent_and_idempotency(client):
    p = new_case(client)
    pid, base = p["id"], workspace(client, p["id"])["baseline_id"]
    body = {"expected_baseline_id": base, "confirmed": True, "full": True, "request_id": "same-request-001"}
    assert client.post(f"/api/projects/{pid}/engineering/runs", json=body).status_code == 400
    body["trusted_project"] = True
    a = post(client, pid, "/runs", **body)
    b = post(client, pid, "/runs", **body)
    assert a["id"] == b["id"]


def test_spec_roundtrip_preserves_human_notes_and_detects_conflict(client):
    pid = new_case(client)["id"]
    text = post(client, pid, "/spec/export", document="# 人工备注\n不能丢失\n")["document"]
    assert text.startswith("# 人工备注\n不能丢失\n")
    assert post(client, pid, "/spec/export", document=text)["document"] == text
    edited = text.replace('"capacity": 2', '"capacity": 3', 1)
    assert client.post(f"/api/projects/{pid}/engineering/spec/export", json={"document": edited}).status_code == 409
    base = workspace(client, pid)["baseline_id"]
    candidate = post(client, pid, "/spec/import", expected_baseline_id=base, document=edited)
    assert workspace(client, pid)["baseline_id"] == base
    post(client, pid, f"/drafts/{candidate['id']}/confirm", expected_baseline_id=base, confirmed=True)
    assert next(o for o in workspace(client, pid)["objects"] if o["kind"] == "RULE")["content"]["capacity"] == 3
    assert client.post(f"/api/projects/{pid}/engineering/spec/import", json={
        "expected_baseline_id": workspace(client, pid)["baseline_id"], "document": text}).status_code == 409


def test_negotiation_uses_formal_capacity_and_requires_adoption(client):
    pid = new_case(client)["id"]
    state = workspace(client, pid)
    rule = next(o for o in state["objects"] if o["kind"] == "RULE")
    body = {"expected_baseline_id": state["baseline_id"], "confirmed": True,
            "rule_id": rule["id"], "existing": 2, "incoming": 1}
    rejected = post(client, pid, "/negotiations", **body)
    assert rejected["content"]["result"]["status"] == "INFEASIBLE"
    candidate = post(client, pid, "/negotiations", **body, allow_capacity_increase=True)
    assert workspace(client, pid)["baseline_id"] == state["baseline_id"]
    post(client, pid, f"/negotiations/{candidate['id']}/adopt", expected_baseline_id=state["baseline_id"],
         confirmed=True, candidate_index=0)
    assert next(o for o in workspace(client, pid)["objects"] if o["kind"] == "RULE")["content"]["capacity"] == 3


def test_training_is_public_process_score_and_persists_submission(client):
    pid = new_case(client)["id"]
    base = workspace(client, pid)["baseline_id"]
    rejected = client.post(f"/api/projects/{pid}/engineering/training", json={
        "expected_baseline_id": base, "confirmed": True})
    assert rejected.status_code == 400
    assert "复验" in rejected.json()["detail"]
    run_and_wait(client, pid)
    training = post(client, pid, "/training", expected_baseline_id=base, confirmed=True)
    report = client.get(f"/api/projects/{pid}/engineering/training/{training['id']}/score").json()
    assert report["score"] == 10
    assert not report["formal_evaluation_available"]
    post(client, pid, f"/training/{training['id']}/change", expected_baseline_id=base, confirmed=True)
    current = workspace(client, pid)["baseline_id"]
    post(client, pid, "/impact-review", expected_baseline_id=current, confirmed=True)
    submitted = post(client, pid, f"/training/{training['id']}/submit", expected_baseline_id=current, confirmed=True)
    assert submitted["content"]["submission"]["score"] == 30
    assert submitted["status"] == "SUBMITTED"


def test_training_changes_the_selected_rule(client):
    pid = new_case(client)["id"]
    original = next(o for o in workspace(client, pid)["objects"] if o["kind"] == "RULE")
    confirm(client, pid, [{"kind": "RULE", "title": "第二条容量规则",
                          "content": {"domain": "campus", "capacity": 7}}])
    state = workspace(client, pid)
    selected = next(o for o in state["objects"] if o["kind"] == "RULE" and o["id"] != original["id"])
    test = next(o for o in state["objects"] if o["kind"] == "TEST")
    confirm(client, pid, [{"id": test["id"], "kind": "TEST", "title": test["title"],
                          "content": {**test["content"], "rule_ids": [original["id"], selected["id"]]}}])
    run_and_wait(client, pid)
    base = workspace(client, pid)["baseline_id"]
    training = post(client, pid, "/training", expected_baseline_id=base,
                    confirmed=True, rule_id=selected["id"])
    assert training["content"]["rule_id"] == selected["id"]
    assert training["content"]["target_capacity"] == 8
    post(client, pid, f"/training/{training['id']}/change", expected_baseline_id=base, confirmed=True)
    rules = {o["id"]: o for o in workspace(client, pid)["objects"] if o["kind"] == "RULE"}
    assert rules[selected["id"]]["content"]["capacity"] == 8
    assert rules[original["id"]]["content"]["capacity"] == 2


def test_architecture_missing_guard_branch_guard_and_exceptions():
    config = {"scope": "*.py", "required_calls": ["auth.check"], "entry_functions": ["enter"], "reason": "访问前必须鉴权"}
    safe = "from auth import check as guard\ndef enter():\n    guard()\n    return 1\n"
    assert not inspect_source(safe, "app.py", config)
    bad = "def enter():\n    return 1\n"
    assert inspect_source(bad, "app.py", config)[0]["status"] == "VIOLATION"
    conditional = "import auth\ndef enter():\n    if False:\n        auth.check()\n"
    assert inspect_source(conditional, "app.py", config)[0]["status"] == "UNKNOWN"
    assert inspect_source(bad, "app.py", {**config, "exception_reason": "迁移期", "exception_until": "2099-01-01"})[0]["status"] == "EXEMPT"
    assert inspect_source(bad, "app.py", {**config, "exception_reason": "过期", "exception_until": "2000-01-01"})[0]["status"] == "VIOLATION"


def test_negotiation_postconditions_and_hard_constraints():
    base = {"capacity": 30, "existing": 30, "incoming": 5}
    assert solve(base)["status"] == "INFEASIBLE"
    waiting = solve({**base, "allow_waitlist": True})
    assert waiting["candidates"][0]["waiting"] == 5
    increased = solve({**base, "allow_capacity_increase": True})
    assert increased["candidates"][0]["capacity"] == 35
    assert solve({**base, "allow_capacity_increase": True, "capacity_limit": 32})["status"] == "INFEASIBLE"
    assert solve({**base, "allow_capacity_increase": True, "group_existing": 30, "group_quota": 30})["status"] == "INFEASIBLE"
    for c in (waiting, increased):
        assert all(satisfies(c["constraints"], p) for p in c["candidates"])


def test_empty_suite_is_not_pass_and_timeout_is_not_pass(tmp_path):
    import sys
    root = tmp_path / "repo"
    root.mkdir()
    (root / "test_empty.py").write_text("# No tests here\n", encoding="utf-8")
    git(root, "init")
    git(root, "add", ".")
    git(root, "-c", "user.name=Test", "-c", "user.email=test@invalid", "commit", "-m", "fixture")
    result = execute(root, commit(root, "HEAD"), [{"id": "empty", "revision_id": "r1",
        "content": {"path": "test_empty.py", "rule_ids": ["r"]}}], "native", threading.Event())
    assert result["results"][0]["verdict"] == "UNKNOWN"
    timed = bounded_run([sys.executable, "-c", "import time; time.sleep(10)"], root, threading.Event(), timeout=.2)
    assert timed["execution_status"] == "TIMEOUT"


def test_unrelated_rule_reuses_only_unchanged_evidence(client):
    pid = new_case(client)["id"]
    before, _ = run_and_wait(client, pid)
    original = before["conclusions"][0]["rule_id"]
    confirm(client, pid, [{"kind": "RULE", "title": "尚未登记测试的独立规则",
                          "content": {"domain": "inventory", "capacity": 8}}])
    after = client.get(f"/api/projects/{pid}/engineering/evidence").json()
    assert next(c for c in after["conclusions"] if c["rule_id"] == original)["status"] == "PASS"
    assert next(iter(after["tests"].values()))["reused"]
    assert not after["baseline_supported"]
    assert any(c["status"] == "UNKNOWN" for c in after["conclusions"])


def test_unknown_impact_and_cyclic_relations_terminate(client):
    pid = new_case(client)["id"]
    state = workspace(client, pid)
    a = next(o for o in state["objects"] if o["kind"] == "RULE")
    b = next(o for o in state["objects"] if o["kind"] == "CODE")
    result = post(client, pid, "/confirm", expected_baseline_id=state["baseline_id"], confirmed=True,
        title="审阅循环依赖", relations=[{"source_id": a["id"], "target_id": b["id"], "kind": "depends_on"},
                                       {"source_id": b["id"], "target_id": a["id"], "kind": "depends_on"}])
    confirm(client, pid, [{"id": a["id"], "kind": "RULE", "title": a["title"],
                          "content": {**a["content"], "capacity": 7}}])
    plan = client.get(f"/api/projects/{pid}/engineering/impact").json()
    assert len(plan["affected"]) <= len(state["objects"])
    assert plan["tests"]
    confirm(client, pid, [{"kind": "CODE", "title": "未知依赖", "content": {"path": "unmapped.py"}}])
    plan = client.get(f"/api/projects/{pid}/engineering/impact").json()
    assert plan["unknown"] and plan["tests"]


def test_service_restart_marks_inflight_unknown_and_lock_is_exclusive(tmp_path):
    from intentflow_core.models import database, EngineeringRun
    from intentflow_core.service import Service
    from intentflow_core.versioning import Versioning
    from intentflow_core.impact.runtime import ExecutionManager
    engine, factory = database("sqlite:///" + (tmp_path / "jobs.sqlite").as_posix())
    with factory.begin() as s:
        p = Service(s, tmp_path / "data", Path(__file__).resolve().parents[2]).create_project("中断测试")
        item = EngineeringRun(project_id=p.id, baseline_id=Versioning(s).ensure(p.id).baseline_id,
                              kind="VERIFICATION", status="RUNNING", inputs={})
        s.add(item)
        s.flush()
        jid = item.id
    manager = ExecutionManager(factory, tmp_path / "data")
    manager.start()
    try:
        with factory.begin() as s:
            assert s.get(EngineeringRun, jid).status == "INTERRUPTED"
        other = ExecutionManager(factory, tmp_path / "data")
        with pytest.raises(RuntimeError, match="已有执行服务"):
            other.start()
    finally:
        manager.stop()
        engine.dispose()


def test_new_independent_repository_not_hardcoded_to_examples(client, tmp_path):
    root = tmp_path / "independent_limits"
    root.mkdir()
    (root / "limits.py").write_text("def allowed(used, incoming, capacity):\n    return 0 <= incoming and used + incoming <= capacity\n", encoding="utf-8")
    (root / "test_limits.py").write_text("import unittest\nfrom limits import allowed\nclass Limits(unittest.TestCase):\n    def test_boundary(self):\n        self.assertTrue(allowed(2, 1, 3))\n        self.assertFalse(allowed(3, 1, 3))\n", encoding="utf-8")
    git(root, "init")
    git(root, "add", ".")
    git(root, "-c", "user.name=Test", "-c", "user.email=test@invalid", "commit", "-m", "independent")
    p = client.post("/api/projects", json={"name": "独立限额项目", "mode": "git", "repository": str(root)}).json()
    pid = p["id"]
    confirm(client, pid, [{"id": "independent-rule", "kind": "RULE", "title": "数量不能超限",
        "content": {"domain": "inventory", "capacity": 3}},
        {"kind": "TEST", "title": "独立断言", "content": {"path": "test_limits.py", "rule_ids": ["independent-rule"]}}])
    post(client, pid, "/code-snapshot", expected_baseline_id=workspace(client, pid)["baseline_id"], confirmed=True)
    evidence, job = run_and_wait(client, pid)
    assert job["status"] == "SUCCEEDED" and evidence["baseline_supported"]
    assert evidence["architecture"]["status"] == "NOT_CONFIGURED"


def test_llm_wait_does_not_hold_write_transaction_and_stale_reply_cannot_confirm(tmp_path):
    import httpx
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import sessionmaker
    from apps.api.main import create_app
    from intentflow_core.versioning import Versioning
    from skill_runtime import load
    from tests.v10.test_v10_workflow import CONTEXT
    project_id = ""
    writes = []
    def handler(request):
        # A genuinely separate DB session can publish a rule while the model is
        # responding. This would lock/fail if the API held its write transaction.
        with sessionmaker(app.state.engine).begin() as s:
            v = Versioning(s)
            writes.append(v.confirm(project_id, v.ensure(project_id).baseline_id,
                [{"kind": "RULE", "title": "模型等待时的新需求", "content": {"domain": "campus", "capacity": 2}}],
                "并发确认需求"))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(CONTEXT)}}]})
    provider = httpx.Client(transport=httpx.MockTransport(handler))
    app = create_app("sqlite:///" + (tmp_path / "llm.sqlite").as_posix(), tmp_path / "data", provider)
    with TestClient(app) as local:
        p = local.post("/api/projects", json={"name": "非阻塞模型", "description": "可并发理解的现有项目", "ai_enabled": True,
            "api_key": "local-test-placeholder", "ai_model": "test-model"}).json()
        project_id = p["id"]
        response = local.post(f"/api/projects/{project_id}/workflow/project-context/runs", json={"mode": "llm"})
        assert response.status_code == 201, response.text
        assert len(writes) == 1
        run = response.json()
        reviewed = local.post(f"/api/projects/{project_id}/runs/{run['id']}/review", json={
            "decision": "accept", "output": CONTEXT, "checklist": [True] * len(load("project-understanding")["checklist"])})
        assert reviewed.status_code == 409, reviewed.text


def test_unified_context_exposes_confirmed_rules_to_analysis(client):
    pid = new_case(client)["id"]
    context = client.get(f"/api/projects/{pid}/context").json()
    rule = next(o for o in context["engineering"]["objects"] if o["kind"] == "RULE")
    assert rule["content"]["capacity"] == 2
    assert context["version_basis"]["baseline_id"] == workspace(client, pid)["baseline_id"]


def test_unified_outcome_uses_current_evidence_and_cannot_close_stale_baseline(client):
    pid = new_case(client)["id"]
    body = {"expected_baseline_id": workspace(client, pid)["baseline_id"], "confirmed": True,
        "title": "现场观察", "observation": "记录来自现场", "metrics": {"实际人数": 2},
        "decision": "CLOSE", "rationale": "工程验证后仍需人工判断现场情况"}
    url = f"/api/projects/{pid}/engineering/outcomes"
    assert client.post(url, json=body).status_code == 400
    evidence, run = run_and_wait(client, pid)
    result = client.post(url, json=body)
    assert result.status_code == 201, result.text
    saved = result.json()
    assert saved["content"]["run_ids"] == [run["id"]]
    assert saved["content"]["baseline_supported_at_confirmation"]
    assert saved["baseline_id"] == evidence["baseline_id"]
    rule = next(o for o in workspace(client, pid)["objects"] if o["kind"] == "RULE")
    confirm(client, pid, [{"id": rule["id"], "kind": "RULE", "title": rule["title"],
                          "content": {**rule["content"], "capacity": 3}}])
    assert client.post(url, json=body).status_code == 409
    body["expected_baseline_id"] = workspace(client, pid)["baseline_id"]
    assert client.post(url, json=body).status_code == 400
    body["decision"] = "OBSERVE"
    assert client.post(url, json=body).status_code == 201
