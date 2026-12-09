"""Timeline joins persisted project facts without writing migration data."""
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from apps.api.main import create_app
from tests.v20.test_decision_options import decision_case
from intentflow_core.models import (
    Artifact, ArtifactScope, Baseline, EngineeringDraft, Iteration, Project,
    ProjectState, TeachingRound,
)


STAMP = "2026-12-08T01:00:00+00:00"
SHA = "a" * 40


@pytest.fixture
def timeline(tmp_path):
    app = create_app(data_root=tmp_path / "data")
    factory = sessionmaker(app.state.engine)
    with factory.begin() as session:
        session.add(Project(id="p", name="案例", details={"teaching_mode": True, "teaching_round": 4}))
        session.flush()
        session.add(Baseline(id="base", project_id="p", title="原基线"))
        session.flush()
        session.add(Iteration(id="iteration", project_id="p", baseline_id="base", number=7))
        session.flush()
        session.add(ProjectState(project_id="p", baseline_id="base", iteration_id="iteration", generation=6))
        session.add(TeachingRound(project_id="p", number=4, status="ACTIVE"))
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 47000)) as client:
        yield client, factory
    app.state.engine.dispose()


def artifact(session, object_id, kind, sources=(), **data):
    session.add(Artifact(id=object_id, project_id="p", kind=kind, title=kind,
                         data={"teaching_round": 4, **data}, sources=list(sources), created_at=STAMP))
    session.flush()
    session.add(ArtifactScope(artifact_id=object_id, iteration_id="iteration", baseline_id="base"))


def draft(session, object_id, kind, **content):
    session.add(EngineeringDraft(id=object_id, project_id="p", baseline_id="base",
                                 kind=kind, content=content, created_at=STAMP))


def nodes(client, **filters):
    response = client.get("/api/projects/p/timeline", params=filters)
    assert response.status_code == 200, response.text
    return response.json()


def test_source_reader_uses_project_scope_and_keeps_only_unlocked_materials(timeline):
    client, factory = timeline
    with factory.begin() as session:
        session.add(TeachingRound(project_id='p',number=1,status='COMPLETED'))
        session.add(TeachingRound(project_id='p',number=2,status='LOCKED'))
        session.add(Project(id='another',name='其他项目'))
        session.flush()
        for key, pid, number in [('old','p',1),('future','p',2),('other','another',1)]:
            session.add(Artifact(id=key,project_id=pid,kind='Evidence',title=key,
                                 data={'teaching_round':number,'content':'原文第一行\r\n原文第二行'}))
        draft(session, 'future-claim', 'LEARNING_SUBMISSION_V2', basis={'round_no': 2})
    read = '/api/projects/p/timeline/materials/'
    assert client.get(read+'old').json()['lines']==['原文第一行','原文第二行']
    assert client.get(read+'future').status_code==404
    assert client.get(read+'other').status_code==404
    sources = '/api/projects/p/timeline/sources/'
    assert client.get(sources+'artifact:future').status_code==404
    assert client.get(sources+'artifact:other').status_code==404
    assert client.get(sources+'draft:future-claim').status_code==404


def test_timeline_links_material_claim_decision_spec_commit_test_event_and_freeze(timeline):
    client, factory = timeline
    with factory.begin() as session:
        artifact(session, "material", "Evidence", content="原始材料", material_version="v1")
        draft(session, "claim", "LEARNING_SUBMISSION_V2", stage="context", basis={"round_no": 4},
              citations=[{"source_id": "material", "source_version": "v1", "line_from": 1, "line_to": 1}])
        draft(session, "feedback", "LEARNING_FEEDBACK", submission_id="claim", ruleset_hash="rules")
        draft(session, "decision", "DECISION_APPLIED", evidence_refs=[{"id": "material", "version": "v1"}],
              option_id="Q", reason="依照登记顺序递补",
              snapshot={"contracts": {"4": {"contract_hash": "decision-hash"}}})
        draft(session, "maintenance", "MAINTENANCE_CONTRACT_APPLIED",
              before_contract={"contract_hash": "decision-hash"}, after_contract={"contract_hash": "new-hash"})
        artifact(session, "problem", "Problem", ["material"])
        artifact(session, "spec", "Specification", ["problem"], contract_hash="decision-hash")
        artifact(session, "intent", "EngineeringIntent", ["spec"])
        artifact(session, "change", "ChangeRecord", ["intent"], final_commit=SHA)
        artifact(session, "test", "Verification", ["change"], final_commit=SHA)
        draft(session, "event", "TEACHING_EVENT", trigger_basis={"evidence_artifact_ids": ["material"]})
        draft(session, "run", "TEACHING_EVENT_EXECUTION", instance_id="event", fixed_commit=SHA,
              output_hash="out")
        item = session.get(TeachingRound, ("p", 4))
        item.status, item.ended_at = "COMPLETED", STAMP
        item.snapshot = {"baseline_id": "base", "code_commit": SHA, "artifact_ids": ["spec", "change", "test"]}
    projected = {entry["source_object_id"]: entry for entry in nodes(client)["nodes"]}
    for target, source in [("claim", "material"), ("feedback", "claim"), ("decision", "material"),
                           ("spec", "decision"), ("spec", "material"), ("intent", "spec"),
                           ("change", "intent"), ("test", "change"), ("run", "event"), ("run", "change"),
                           ("round:4", "test")]:
        assert projected[source]["node_id"] in projected[target]["upstream_node_ids"], (target, source)
    assert projected["claim"]["source_locator"]["citations"] == [{"id": "material", "line_from": 1, "line_to": 1}]
    assert projected["round:4"]["validity_state"] == "VALID"
    sources = "/api/projects/p/timeline/sources/"
    assert client.get(sources + "draft:decision").json()["reason"] == "依照登记顺序递补"
    assert client.get(sources + "draft:maintenance").json()["after_contract"]["contract_hash"] == "new-hash"
    assert client.get(sources + "draft:run").json()["fixed_commit"] == SHA
    assert client.get(sources + "artifact:test").json()["final_commit"] == SHA
    assert client.get(sources + "draft:not-in-timeline").status_code == 404


def test_upstream_baseline_or_commit_change_propagates_stale_reason_along_timeline(timeline):
    client, factory = timeline
    with factory.begin() as session:
        artifact(session, "spec", "Specification")
        artifact(session, "intent", "EngineeringIntent", ["spec"])
        artifact(session, "change", "ChangeRecord", ["intent"], final_commit=SHA)
        artifact(session, "test", "Verification", ["change"], final_commit=SHA)
        newer = "b" * 40
        artifact(session, "new-change", "ChangeRecord", ["intent"], final_commit=newer)
        session.get(Artifact, "change").status = "SUPERSEDED"
    stale = {row["source_object_id"]: row for row in nodes(client, validity_state="STALE")["nodes"]}
    assert "test" in stale
    assert stale["test"]["invalidation_reason"]
    assert nodes(client, node_kind="CODE_COMMIT", validity_state="SUPERSEDED")["nodes"][0]["source_object_id"] == "change"
    with factory.begin() as session:
        session.add(Baseline(id="next", project_id="p", title="新基线", parent_id="base", code_commit=newer))
        session.flush()
        session.add(Iteration(id="iteration-8", project_id="p", baseline_id="next", number=8))
        session.flush()
        state = session.get(ProjectState, "p")
        state.baseline_id, state.iteration_id, state.generation = "next", "iteration-8", 7
    stale = {row["source_object_id"]: row for row in nodes(client, validity_state="STALE")["nodes"]}
    assert {"spec", "intent", "test"} <= stale.keys()


def test_missing_legacy_source_reported_honestly_and_cursor_pagination_is_stable(timeline):
    client, factory = timeline
    with factory.begin() as session:
        session.add(Project(id="foreign", name="另一个项目"))
        session.flush()
        session.add(Artifact(id="foreign-artifact", project_id="foreign", kind="Evidence", title="其他项目",
                             data={"teaching_round": 4}))
        artifact(session, "legacy-spec", "Specification", ["foreign-artifact", "missing"])
        for object_id in ["a", "b", "c"]:
            artifact(session, object_id, "Evidence", content=object_id)
    first = nodes(client, limit=2)
    assert first["next_cursor"]
    second = nodes(client, limit=2, cursor=first["next_cursor"])
    assert second["next_cursor"] is None
    results = first["nodes"] + second["nodes"]
    assert len({row["node_id"] for row in results}) == len(results) == 4
    legacy = next(row for row in results if row["source_object_id"] == "legacy-spec")
    assert legacy["validity_state"] == "MISSING_SOURCE"
    assert legacy["upstream_node_ids"] == []
    assert "foreign-artifact" not in str(results)
    assert client.get("/api/projects/p/timeline", params={"cursor": "invalid"}).status_code == 400
    with factory.begin() as session:
        legacy_project = Project(id="old", name="旧版", details={"teaching_mode": True})
        session.add(legacy_project)
        session.flush()
        session.add(Artifact(id="old-record", project_id="old", kind="Evidence", title="旧材料", data={}))
    response = client.get("/api/projects/old/timeline")
    assert response.status_code == 200
    assert response.json()["nodes"][0]["validity_state"] == "MISSING_SOURCE"
    with factory() as session:
        assert session.get(ProjectState, "old") is None
        assert session.scalar(select(Artifact).where(Artifact.id == "old-record")).data == {}


def test_engineering_iteration_and_teaching_round_remain_distinct_in_nodes(timeline):
    client, factory = timeline
    with factory.begin() as session:
        artifact(session, "spec", "Specification")
    rows = nodes(client, round_no=4, node_kind="SPECIFICATION")["nodes"]
    assert [(row["round_no"], row["iteration_number"]) for row in rows] == [(4, 7)]
    assert not nodes(client, round_no=3)["nodes"]


def test_live_event_replay_tracks_head_and_rebased_event_uses_its_current_basis(decision_case):
    from adapters.git import commit, git
    from intentflow_core.versioning import Versioning
    from tests.v35.test_event_replay_and_recovery import prepare_round4
    from tests.v35.test_event_triggers_and_contracts import path

    client, pid, repo, event, fixed, basis = prepare_round4(decision_case)
    event_path = f'{path(pid)}/{event["id"]}'
    replay = client.post(event_path + "/replays", json={
        "fixed_commit": fixed, "expected_basis": basis, "request_id": "timeline-replay",
    })
    assert replay.status_code == 201, replay.text

    def entries():
        response = client.get(f"/api/projects/{pid}/timeline")
        assert response.status_code == 200, response.text
        return {row["source_object_id"]: row for row in response.json()["nodes"]}

    execution_id = replay.json()["id"]
    original = entries()
    assert original[execution_id]["validity_state"] == "VALID"
    git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-m", "新的固定提交")
    changed = entries()
    assert changed[execution_id]["validity_state"] == "STALE"
    assert changed[execution_id]["source_locator"]["commit"] == fixed

    with decision_case[2].begin() as session:
        versioning = Versioning(session)
        versioning.confirm(pid, versioning.ensure(pid).baseline_id, [], "修改当前工程基线", code_commit=commit(repo, "HEAD"))
    current = client.get(path(pid)).json()["basis"]
    response = client.post(event_path + "/rebase", json={
        "expected_basis": current, "request_id": "timeline-rebase", "confirmed": True,
        "reason": "核对新基线和原始事件材料，继续在新依据上追踪同一问题。",
    })
    assert response.status_code == 200, response.text
    rebased = entries()
    assert rebased[event["id"]]["validity_state"] == "VALID"
    assert rebased[execution_id]["validity_state"] == "STALE"
