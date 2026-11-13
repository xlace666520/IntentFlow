"""V1.1/V1.2 acceptance: historic facts survive; stale approvals cannot pass."""
import sqlite3
import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from apps.api.main import create_app
from intentflow_core.models import (
    Artifact, Baseline, DatabaseMigrationError, DatabaseMigrationRequired,
    Project, Revision, database,
)
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning
from intentflow_core.behavior import transition

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def client(tmp_path):
    app = create_app("sqlite:///" + (tmp_path / "test.sqlite").as_posix(), tmp_path / "data")
    with TestClient(app) as value:
        yield value


def project(client):
    response = client.post("/api/projects", json={"name": "版本测试", "description": "已有项目"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_v21_project_description_can_unblock_first_stage(client):
    created = client.post("/api/projects", json={"name": "待补说明", "mode": "blank"}).json()
    pid = created["id"]
    assert not client.get(f"/api/projects/{pid}/workflow/project-context/input").json()["ready"]
    updated = client.patch(f"/api/projects/{pid}", json={"description": "面向学生的预约流程改进"})
    assert updated.status_code == 200
    assert updated.json()["description"] == "面向学生的预约流程改进"
    assert client.get(f"/api/projects/{pid}/workflow/project-context/input").json()["ready"]
    assert client.patch(f"/api/projects/{pid}", json={"description": "  "}).status_code == 400


def test_projects_have_configurable_agile_plan_with_four_round_minimum(client):
    created = client.post("/api/projects", json={"name": "敏捷计划", "mode": "blank",
        "iteration_count": 6, "iteration_length_weeks": 3,
        "iteration_goals": ["先验证核心价值"]}).json()
    agile = created["details"]["agile"]
    assert agile["method"] == "agile"
    assert agile["plan_type"] == "teaching_route"
    assert agile["progress_semantics"] == "planned_not_measured"
    assert agile["iteration_count"] == 6
    assert agile["length_weeks"] == 3
    assert agile["iterations"][0]["goal"] == "先验证核心价值"
    assert [item["title"] for item in agile["iterations"][:4]] == [
        "最小可用原型", "前向部署与用户访谈", "从数据中获取需求", "运行与维护"]
    assert client.post("/api/projects", json={"name": "轮数不足", "iteration_count": 3}).status_code == 422


def test_health_reports_v3(client):
    from intentflow_core.release import VERSION
    health = client.get("/api/health").json()
    assert health["version"] == VERSION
    assert health["release_stage"] == "local-release"


def workspace(client, pid):
    return client.get(f"/api/projects/{pid}/engineering").json()


def change(client, pid, bid, content=None, oid=None):
    return client.post(f"/api/projects/{pid}/engineering/confirm", json={
        "expected_baseline_id": bid, "confirmed": True, "title": "确认报名规则",
        "changes": [{"id": oid, "kind": "RULE", "title": "报名规则",
                     "content": content or {"domain": "campus", "capacity": 2}}]})


def test_revision_history_and_stale_confirmation(client):
    pid = project(client)
    old = workspace(client, pid)
    response = change(client, pid, old["baseline_id"])
    assert response.status_code == 200, response.text
    current = workspace(client, pid)
    oid = current["objects"][0]["id"]
    assert current["generation"] == 1
    stale = change(client, pid, old["baseline_id"])
    assert stale.status_code == 409
    assert stale.json()["code"] == "STALE_BASELINE"
    assert len(workspace(client, pid)["objects"]) == 1
    response = change(client, pid, current["baseline_id"], {"domain": "campus", "capacity": 3}, oid)
    assert response.status_code == 200, response.text
    history = client.get(f"/api/projects/{pid}/engineering/objects/{oid}/history").json()
    assert [r["content"]["capacity"] for r in history] == [2, 3]
    assert history[1]["parent_id"] == history[0]["id"]


def test_cross_project_and_malformed_batch_roll_back(client):
    a, b = project(client), project(client)
    assert change(client, a, workspace(client, a)["baseline_id"]).status_code == 200
    astate, bstate = workspace(client, a), workspace(client, b)
    oid = astate["objects"][0]["id"]
    assert change(client, b, bstate["baseline_id"], oid=oid).status_code == 400
    assert client.get(f"/api/projects/{b}/engineering/objects/{oid}/history").status_code == 400
    response = client.post(f"/api/projects/{a}/engineering/confirm", json={
        "expected_baseline_id": astate["baseline_id"], "confirmed": True, "title": "原子批次",
        "changes": [{"kind": "RULE", "title": "正常", "content": {"domain": "campus", "capacity": 5}},
                    {"kind": "RULE", "title": "错误", "content": {"domain": "campus", "capacity": -1}}]})
    assert response.status_code == 400
    assert workspace(client, a)["baseline_id"] == astate["baseline_id"]
    assert len(workspace(client, a)["objects"]) == 1


def test_draft_cancel_and_expired_draft_do_not_change_baseline(client):
    pid = project(client)
    base = workspace(client, pid)["baseline_id"]
    body = {"expected_baseline_id": base, "title": "候选", "changes": [
        {"kind": "RULE", "title": "规则", "content": {"domain": "inventory", "capacity": 5}}]}
    draft = client.post(f"/api/projects/{pid}/engineering/drafts", json=body).json()
    assert workspace(client, pid)["baseline_id"] == base
    assert client.post(f"/api/projects/{pid}/engineering/drafts/{draft['id']}/cancel").status_code == 200
    assert workspace(client, pid)["objects"] == []
    draft = client.post(f"/api/projects/{pid}/engineering/drafts", json=body).json()
    assert change(client, pid, base).status_code == 200
    assert client.post(f"/api/projects/{pid}/engineering/drafts/{draft['id']}/confirm", json={
        "expected_baseline_id": base, "confirmed": True}).status_code == 409


def test_old_outputs_do_not_complete_new_iteration(tmp_path):
    engine, factory = database("sqlite:///" + (tmp_path / "workflow.sqlite").as_posix())
    with factory.begin() as s:
        service = Service(s, tmp_path / "data", ROOT)
        p = service.create_project("项目", "说明")
        service.put(p.id, "Context", "上下文", {})
        service.put(p.id, "Problem", "问题", {})
        service.put(p.id, "Specification", "需求", {})
        before = service.workflow(p.id)
        assert next(x for x in before["steps"] if x["id"] == "specification")["status"] == "completed"
        v = Versioning(s)
        v.confirm(p.id, v.ensure(p.id).baseline_id, [{"kind": "RULE", "title": "规则",
                  "content": {"domain": "campus", "capacity": 2}}], "新轮次")
        after = service.workflow(p.id)
        assert next(x for x in after["steps"] if x["id"] == "specification")["status"] == "blocked"
        assert len(list(s.scalars(select(Artifact)))) == 3
        assert next(x for x in after["steps"] if x["id"] == "project-context")["status"] == "completed"
    engine.dispose()


def test_formal_revision_and_baseline_are_immutable(tmp_path):
    engine, factory = database("sqlite:///" + (tmp_path / "immutable.sqlite").as_posix())
    with factory.begin() as s:
        svc = Service(s, tmp_path, ROOT)
        p = svc.create_project("不可变", "说明")
        svc.put(p.id, "Evidence", "证据", {"content": "真实事实"})
    for model in (Revision, Baseline):
        with pytest.raises(ValueError, match="不可覆盖"):
            with factory.begin() as s:
                row = s.scalars(select(model)).first()
                row.title = "覆盖旧内容"
    engine.dispose()


def test_legacy_sqlite_backup_precedes_schema_upgrade(tmp_path):
    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY, name TEXT, description TEXT, repository TEXT, created_at TEXT)")
        db.execute("INSERT INTO projects VALUES ('old', '旧项目', '说明', '', '2025')")
    with pytest.raises(DatabaseMigrationRequired):
        database("sqlite:///" + path.as_posix())
    engine, factory = database("sqlite:///" + path.as_posix(), allow_migration=True)
    backups = list((tmp_path / "backups").glob("*.sqlite"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as db:
        assert db.execute("SELECT name FROM projects").fetchone()[0] == "旧项目"
        assert not db.execute("SELECT name FROM sqlite_master WHERE name='project_version_state'").fetchone()
    with factory.begin() as s:
        assert Versioning(s).ensure("old").generation == 0
    engine.dispose()
    engine2, _ = database("sqlite:///" + path.as_posix())
    assert len(list((tmp_path / "backups").glob("*.sqlite"))) == 1
    engine2.dispose()


def test_migration_validation_runs_only_on_new_copy_and_preserves_source(tmp_path):
    source = tmp_path / "source.sqlite"
    destination = tmp_path / "migrated.sqlite"
    with sqlite3.connect(source) as db:
        db.execute("CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY, name TEXT, description TEXT, repository TEXT, created_at TEXT)")
        db.execute("INSERT INTO projects VALUES ('old', '旧项目', '说明', '', '2025')")
    before = source.read_bytes()

    from scripts.validate_v2_migration import validate
    result = validate(source, destination)

    assert result["status"] == "PASS"
    assert result["source_unchanged"] is True
    assert result["preserved_rows"] == {"projects": 1}
    assert source.read_bytes() == before
    with sqlite3.connect(destination) as db:
        assert db.execute("SELECT name FROM projects").fetchone()[0] == "旧项目"
        assert db.execute("SELECT name FROM sqlite_master WHERE name='project_version_state'").fetchone()


def test_database_initialization_and_migration_failure_are_atomic(tmp_path, monkeypatch):
    empty = tmp_path / "empty.sqlite"
    engine, _ = database("sqlite:///" + empty.as_posix())
    assert "projects" in inspect(engine).get_table_names()
    assert not (tmp_path / "backups").exists()
    engine.dispose()

    legacy = tmp_path / "legacy.sqlite"
    with sqlite3.connect(legacy) as db:
        db.execute("CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY, name TEXT, description TEXT, repository TEXT, created_at TEXT)")
        db.execute("INSERT INTO projects VALUES ('old', '旧项目', '说明', '', '2025')")
    from intentflow_core import models
    original_migrate = models._migrate

    def interrupted(bind):
        original_migrate(bind)
        raise RuntimeError("simulated interruption")

    monkeypatch.setattr(models, "_migrate", interrupted)
    with pytest.raises(DatabaseMigrationError, match="未保留半完成结构"):
        database("sqlite:///" + legacy.as_posix(), allow_migration=True)
    with sqlite3.connect(legacy) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT name FROM projects").fetchone()[0] == "旧项目"
        assert not db.execute("SELECT name FROM sqlite_master WHERE name='project_version_state'").fetchone()


def test_backup_failure_does_not_modify_legacy_database(tmp_path, monkeypatch):
    legacy = tmp_path / "backup-failure.sqlite"
    with sqlite3.connect(legacy) as db:
        db.execute("CREATE TABLE projects (id VARCHAR(36) PRIMARY KEY, name TEXT, description TEXT, repository TEXT, created_at TEXT)")
        db.execute("INSERT INTO projects VALUES ('old', '旧项目', '说明', '', '2025')")
    before = legacy.read_bytes()
    from intentflow_core import models

    def fail_backup(source, destination):
        raise OSError("disk full")

    monkeypatch.setattr(models, "_backup_sqlite", fail_backup)
    with pytest.raises(DatabaseMigrationError):
        database("sqlite:///" + legacy.as_posix(), allow_migration=True)
    assert legacy.read_bytes() == before
    assert not (tmp_path / "backups").exists()


def test_nonempty_partial_schema_is_not_treated_as_a_new_database(tmp_path):
    partial = tmp_path / "partial.sqlite"
    with sqlite3.connect(partial) as db:
        db.execute("CREATE TABLE unexpected_existing_data (value TEXT)")
        db.execute("INSERT INTO unexpected_existing_data VALUES ('keep')")
    before = partial.read_bytes()
    with pytest.raises(DatabaseMigrationRequired):
        database("sqlite:///" + partial.as_posix())
    assert partial.read_bytes() == before


def test_repository_path_repair_requires_explicit_authorization(tmp_path):
    data = tmp_path / "data"
    current = data / "repositories" / "project-a"
    current.mkdir(parents=True)
    url = "sqlite:///" + (tmp_path / "paths.sqlite").as_posix()
    engine, factory = database(url)
    with factory.begin() as session:
        session.add(Project(id="project-a", name="路径测试",
                            repository="Z:/moved/repositories/project-a"))
    engine.dispose()

    application = create_app(url, data)
    assert application.state.repository_paths == {
        "repair_candidates": 1, "repaired": 0, "automatic_repair": False,
    }
    with factory() as session:
        assert session.get(Project, "project-a").repository.startswith("Z:")
    application.state.engine.dispose()

    allowed = create_app(url, data, allow_repository_path_repair=True)
    assert allowed.state.repository_paths == {
        "repair_candidates": 1, "repaired": 1, "automatic_repair": True,
    }
    with factory() as session:
        assert Path(session.get(Project, "project-a").repository) == current
    allowed.state.engine.dispose()


def test_launcher_path_repair_entry_point_updates_moved_managed_repositories(tmp_path):
    from intentflow_core.projects import repair_repository_paths_in_data_root

    data = tmp_path / "moved-data"
    current = data / "repositories" / "project-a"
    current.mkdir(parents=True)
    url = "sqlite:///" + (data / "intentflow.db").as_posix()
    engine, factory = database(url)
    with factory.begin() as session:
        session.add(Project(id="project-a", name="路径测试",
                            repository="Z:/old-location/repositories/project-a"))
    engine.dispose()

    assert repair_repository_paths_in_data_root(data, url) == 1
    engine, factory = database(url)
    with factory() as session:
        assert Path(session.get(Project, "project-a").repository) == current
    engine.dispose()


def test_api_module_exposes_lazy_app_without_initializing_default_data(tmp_path, monkeypatch):
    target = tmp_path / "import-only"
    monkeypatch.setenv("INTENTFLOW_DATA_DIR", str(target))
    monkeypatch.setenv("INTENTFLOW_LAUNCHER_ROOT", str(ROOT))
    monkeypatch.setenv("INTENTFLOW_LAUNCHER_DATA_DIR", str(target))
    module = importlib.reload(importlib.import_module("apps.api.main"))
    assert module.app._app is None
    assert not target.exists()
    with TestClient(module.app) as lazy_client:
        assert lazy_client.get("/api/health").status_code == 200
    assert target.is_dir()
    module.app._get().state.engine.dispose()


def test_prototype_capacity_cancel_approval_and_waitlist():
    rule = {"domain": "campus", "capacity": 1, "cancel_requires_approval": True, "waitlist_enabled": True}
    state = transition(rule, {}, {"event": "enroll", "user": "甲"})["state"]
    state = transition(rule, state, {"event": "enroll", "user": "乙"})["state"]
    assert [e["status"] for e in state["entries"]] == ["enrolled", "waiting"]
    state = transition(rule, state, {"event": "cancel", "user": "甲"})["state"]
    assert [e["status"] for e in state["entries"]] == ["pending_cancel", "waiting"]
    state = transition(rule, state, {"event": "approve", "user": "甲"})["state"]
    assert [e["status"] for e in state["entries"]] == ["cancelled", "enrolled"]


def test_inventory_quantity_and_reservation_boundaries():
    rule = {"domain": "inventory", "capacity": 3}
    state = transition(rule, {}, {"event": "enroll", "user": "甲", "quantity": 2})["state"]
    assert not transition(rule, state, {"event": "enroll", "user": "乙", "quantity": 2})["accepted"]
    rule = {"domain": "reservation", "capacity": 1}
    state = transition(rule, {}, {"event": "enroll", "user": "甲", "start": 0, "end": 60})["state"]
    assert transition(rule, state, {"event": "enroll", "user": "乙", "start": 60, "end": 120})["accepted"]
    assert not transition(rule, state, {"event": "enroll", "user": "乙", "start": 59, "end": 120})["accepted"]


def test_prototype_refresh_and_stale_session(client):
    pid = project(client)
    assert change(client, pid, workspace(client, pid)["baseline_id"]).status_code == 200
    state = workspace(client, pid)
    session = client.post(f"/api/projects/{pid}/engineering/prototypes", json={
        "rule_id": state["objects"][0]["id"], "expected_baseline_id": state["baseline_id"]}).json()
    url = f"/api/projects/{pid}/engineering/prototypes/{session['id']}/actions"
    response = client.post(url, json={"event": "enroll", "user": "甲"})
    assert response.status_code == 200, response.text
    assert response.json()["outcome"]["evidence_type"] == "prototype_simulation"
    saved = client.get(f"/api/projects/{pid}/engineering/drafts").json()
    assert saved[0]["content"]["state"]["entries"][0]["user"] == "甲"
    assert change(client, pid, state["baseline_id"], oid=state["objects"][0]["id"]).status_code == 200
    assert client.post(url, json={"event": "cancel", "user": "甲"}).status_code == 409


def test_concurrent_confirmations_publish_exactly_one_revision(client):
    from concurrent.futures import ThreadPoolExecutor
    pid = project(client)
    assert change(client, pid, workspace(client, pid)["baseline_id"]).status_code == 200
    state = workspace(client, pid)
    oid = state["objects"][0]["id"]
    def attempt(capacity):
        return change(client, pid, state["baseline_id"], {"domain": "campus", "capacity": capacity}, oid).status_code
    with ThreadPoolExecutor(2) as pool:
        statuses = list(pool.map(attempt, [4, 5]))
    assert sorted(statuses) == [200, 409]
    history = client.get(f"/api/projects/{pid}/engineering/objects/{oid}/history").json()
    assert [r["number"] for r in history] == [1, 2]
    assert workspace(client, pid)["generation"] == 2
