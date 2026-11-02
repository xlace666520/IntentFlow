"""Focused checks for project isolation, busy tasks and atomic deletion."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from apps.api.main import create_app
from intentflow_core.models import (
    AISuggestion, Artifact, Base, EngineeringDraft, EngineeringEvent,
    EngineeringRun, LearningNote, SkillRun, TypedRelation,
)
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def setup(tmp_path):
    app = create_app("sqlite:///" + (tmp_path / "test.sqlite").as_posix(), tmp_path / "data")
    engine = app.state.engine

    def enforce_foreign_keys(connection, *_):
        connection.execute("PRAGMA foreign_keys=ON")

    event.listen(engine, "checkout", enforce_foreign_keys)
    with TestClient(app) as client:
        yield client, engine, tmp_path
    engine.dispose()


def populate(engine, tmp_path, name):
    with Session(engine) as session, session.begin():
        svc = Service(session, tmp_path / "data", ROOT)
        project = svc.create_project(name, "删除功能检查")
        state = Versioning(session).ensure(project.id)
        first = svc.put(project.id, "Evidence", "原始材料", {"content": "证据"})
        second = svc.put(project.id, "Evidence", "关联材料", {"content": "证据"}, [first.id])
        run = SkillRun(project_id=project.id, skill_id="project-understanding", version="1.0",
                       mode="llm", status="DRAFT", sources=[], inputs={})
        session.add(run)
        session.flush()
        session.add_all([
            AISuggestion(project_id=project.id, skill_run_id=run.id, workflow_step="project-context",
                         provider="test", model="test", input_snapshot_hash="test", output={}),
            EngineeringRun(project_id=project.id, baseline_id=state.baseline_id,
                           kind="VERIFICATION", status="SUCCEEDED", inputs={}),
            EngineeringDraft(project_id=project.id, baseline_id=state.baseline_id,
                             kind="REQUIREMENT", content={}),
            EngineeringEvent(project_id=project.id, kind="TEST", details={}),
            LearningNote(project_id=project.id, stage="project-context", content={}),
            TypedRelation(project_id=project.id, baseline_id=state.baseline_id,
                          source_id=first.id, target_id=second.id, kind="SUPPORTS"),
        ])
        marker = tmp_path / name / "source.py"
        marker.parent.mkdir()
        marker.write_text("SOURCE = 1\n", encoding="utf-8")
        project.repository = str(marker.parent)
        return project.id, marker


def snapshot(engine):
    with engine.connect() as connection:
        return {table.name: sorted(map(repr, connection.execute(select(table)).all()))
                for table in Base.metadata.sorted_tables}


def test_delete_cleans_related_records_and_preserves_other_project_and_files(setup):
    client, engine, tmp_path = setup
    kept, kept_file = populate(engine, tmp_path, "保留项目")
    expected = snapshot(engine)
    removed, source_file = populate(engine, tmp_path, "待删项目")

    response = client.delete(f"/api/projects/{removed}")
    assert response.status_code == 200, response.text
    assert response.json() == {"id": removed, "name": "待删项目"}
    assert snapshot(engine) == expected
    assert source_file.read_text(encoding="utf-8") == kept_file.read_text(encoding="utf-8")
    assert [p["id"] for p in client.get("/api/projects").json()] == [kept]
    assert client.delete(f"/api/projects/{removed}").status_code == 404


def test_delete_refuses_active_analysis_and_verification(setup):
    client, engine, tmp_path = setup
    pid, _ = populate(engine, tmp_path, "执行中项目")
    states = [(SkillRun, "GENERATING", "DRAFT"),
              (EngineeringRun, "QUEUED", "SUCCEEDED"),
              (EngineeringRun, "RUNNING", "SUCCEEDED"),
              (EngineeringRun, "CANCELLING", "SUCCEEDED")]
    for model, active, idle in states:
        with Session(engine) as session, session.begin():
            item = session.scalar(select(model).where(model.project_id == pid))
            item.status = active
        before = snapshot(engine)
        response = client.delete(f"/api/projects/{pid}")
        assert response.status_code == 409, response.text
        assert snapshot(engine) == before
        with Session(engine) as session, session.begin():
            session.scalar(select(model).where(model.project_id == pid)).status = idle

    with Session(engine) as session, session.begin():
        Service(session, tmp_path / "data", ROOT).put(pid, "ChangeRecord", "验证中", {"status": "VERIFYING"})
    before = snapshot(engine)
    assert client.delete(f"/api/projects/{pid}").status_code == 409
    assert snapshot(engine) == before


def test_failed_deletion_rolls_back_and_can_be_retried(setup):
    client, engine, tmp_path = setup
    pid, _ = populate(engine, tmp_path, "回滚项目")
    before = snapshot(engine)

    def fail_near_end(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("DELETE FROM projects "):
            raise ValueError("测试删除失败")

    event.listen(engine, "before_cursor_execute", fail_near_end)
    try:
        assert client.delete(f"/api/projects/{pid}").status_code == 400
    finally:
        event.remove(engine, "before_cursor_execute", fail_near_end)
    assert snapshot(engine) == before
    assert client.delete(f"/api/projects/{pid}").status_code == 200


def test_delete_refuses_an_in_flight_project_request(setup, monkeypatch):
    client, engine, tmp_path = setup
    pid, _ = populate(engine, tmp_path, "并行操作项目")
    entered, release = Event(), Event()
    original = Service.update_project_description

    def paused_update(self, project_id, description):
        entered.set()
        assert release.wait(10)
        return original(self, project_id, description)

    monkeypatch.setattr(Service, "update_project_description", paused_update)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(client.patch, f"/api/projects/{pid}", json={"description": "更新说明"})
        try:
            assert entered.wait(10)
            assert client.delete(f"/api/projects/{pid}").status_code == 409
        finally:
            release.set()
        assert future.result(timeout=10).status_code == 200
    assert client.delete(f"/api/projects/{pid}").status_code == 200
