"""The common case API preserves existing projects and frozen property evidence."""
from copy import deepcopy

from sqlalchemy.orm import sessionmaker

from intentflow_core.models import Project, TeachingRound
from tests.v20.test_decision_options import decision_case
from tests.v35.test_event_triggers_and_contracts import move_to_round_four, trigger
from tests.v36.test_case_packages_and_sandbox import local


def test_legacy_property_round_and_materials_can_be_read_without_retargeting(local):
    client, _ = local
    created = client.post('/api/projects',json={'name':'旧版固定路线','mode':'property'})
    assert created.status_code == 201, created.text
    project = created.json()
    assert project['details']['case_id'] == 'property-management'
    factory = sessionmaker(client.app.state.engine)
    with factory.begin() as session:
        row = session.get(Project,project['id'])
        details = {key:value for key,value in row.details.items()
                   if key not in {'case_id','case_version','adapter_id','case_round_bindings'}}
        row.details = {**details,'contract_version':'property-contract-legacy','decision_workflow':''}
        original = deepcopy(row.details)
    base = f'/api/projects/{project["id"]}'
    previous = client.get(base+'/property').json()
    current = client.get(base+'/case').json()
    assert current['case']['adapter_id'] == 'property-management'
    assert all(previous[key] == current[key] for key in previous)
    assert current['case']['workspace']['actions']
    assert client.get(base+'/property/rounds/1/materials').json() == client.get(base+'/case/rounds/1/materials').json()
    with factory.begin() as session:
        assert session.get(Project,project['id']).details == original


def test_maintenance_events_and_frozen_decision_keep_the_same_evidence(decision_case):
    client,pid,_,factory = move_to_round_four(decision_case,'C')
    assert trigger(client,pid).status_code == 201
    base = f'/api/projects/{pid}'
    with factory.begin() as session:
        row = session.get(Project,pid)
        original = deepcopy(row.details)
        third = deepcopy(session.get(TeachingRound,(pid,3)).snapshot)
    legacy = client.get(base+'/property').json()
    generic = client.get(base+'/case').json()
    assert legacy['decision_record'] == generic['decision_record']
    assert generic['contract']['contract_hash'] == legacy['contract']['contract_hash']
    assert client.get(base+'/case/rounds/4/materials').json() == client.get(base+'/property/rounds/4/materials').json()
    with factory.begin() as session:
        assert session.get(Project,pid).details == original
        assert session.get(TeachingRound,(pid,3)).snapshot == third
