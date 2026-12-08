"""Fourth-round event scope, recovery and controlled maintenance releases."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from adapters.git import commit, git
from intentflow_core import teaching
from intentflow_core import decision_release
from intentflow_core.models import Project, TeachingRound
from intentflow_core.service import Service
from tests.v20.test_decision_apply_recovery import apply
from tests.v20.test_decision_options import decision_case, preview
from apps.api.main import ROOT
from intentflow_core.versioning import VersionConflict


def move_to_round_four(fixture, option='C'):
    client, project, factory, data = fixture
    pid = project['id']
    apply(client, pid, preview(client, pid, option).json(), key=f'fourth-round-{option}')
    with factory.begin() as session:
        row = session.get(Project, pid)
        row.details = {**row.details, 'teaching_round':4, 'teaching_round_status':'ACTIVE'}
        session.get(TeachingRound, (pid, 3)).status = 'COMPLETED'
        session.get(TeachingRound, (pid, 4)).status = 'ACTIVE'
        teaching.load_materials(Service(session, data, ROOT), pid, 4)
    return client, pid, Path(project['repository']), factory


def path(pid):
    return f'/api/projects/{pid}/teaching/events'


def trigger(client, pid, event='EVT-C-CHG-01', name='event-trigger-1'):
    current = client.get(path(pid)).json()
    return client.post(path(pid)+'/trigger', json={'event_id':event,'definition_revision':'1.0',
        'expected_basis':current['basis'],'request_id':name})


def test_trigger_rejected_before_round4_or_for_mismatched_branch_option(decision_case):
    client, project, _, _ = decision_case
    response = client.post(path(project['id'])+'/trigger', json={'event_id':'EVT-C-CHG-01','definition_revision':'1.0',
                                                              'expected_basis':{},'request_id':'too-early'})
    assert response.status_code == 409
    client, pid, _, _ = move_to_round_four(decision_case)
    assert trigger(client,pid,'EVT-A-CHG-01').status_code == 409


def test_trigger_idempotency_and_event_material_in_learning_guide(decision_case):
    client,pid,_,_ = move_to_round_four(decision_case)
    event_path = path(pid)
    before = client.get(event_path).json()
    assert before['instances'] == []
    body = {'event_id':'EVT-C-CHG-01','definition_revision':'1.0',
            'expected_basis':before['basis'],'request_id':'same-event-trigger'}
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(lambda _: client.post(event_path+'/trigger',json=body), range(2)))
    assert sorted([first.status_code,second.status_code]) == [200,201]
    instance = first.json()
    assert instance['id'] == second.json()['id']
    opened = instance['content']['opened_evidence_artifact_ids']
    assert len(opened) == 1
    guide = client.get(f'/api/projects/{pid}/learning/guide/problem-evidence').json()
    assert opened[0] in {material['id'] for material in guide['materials']}
    changed = {**body,'definition_revision':'other'}
    assert client.post(event_path+'/trigger',json=changed).status_code == 409


def test_round4_contract_preview_and_apply_preserves_round3_and_links_successor(decision_case):
    client,pid,repo,factory = move_to_round_four(decision_case)
    with factory() as session:
        original = session.get(Project,pid).details['decision_contracts']
    instance = trigger(client,pid).json()
    base = path(pid)
    operations = f'{base}/{instance["id"]}/contract-previews'
    current = client.get(base).json()['basis']
    before_code = commit(repo,'HEAD')
    result = client.post(operations,json={'expected_basis':current})
    assert result.status_code == 201, result.text
    candidate = result.json()
    assert candidate['before_contract']['contract_hash'] != candidate['after_contract']['contract_hash']
    assert '15' in candidate['after_contract']['task']
    assert commit(repo,'HEAD') == before_code
    body = {'expected_basis':current,'request_id':'maintenance-apply-c','confirmed':True}
    endpoint = f'{operations}/{candidate["preview_id"]}/apply'
    applied = client.post(endpoint,json=body)
    assert applied.status_code == 201, applied.text
    successor = applied.json()['successor']
    assert successor['content']['predecessor_id'] == instance['id']
    assert successor['content']['trigger_basis'] == instance['content']['trigger_basis']
    state = client.get(base).json()
    previous = next(item for item in state['instances'] if item['id'] == instance['id'])
    assert previous['content']['status'] == 'SUPERSEDED'
    assert commit(repo,'HEAD') != before_code
    assert not git(repo,'status','--porcelain').strip()
    assert client.post(endpoint,json=body).status_code == 200
    with factory() as session:
        from intentflow_core.case_contracts import for_project
        p = session.get(Project,pid)
        assert p.details['decision_contracts'] == original
        assert for_project(p)['contract_hash'] == candidate['after_contract']['contract_hash']


def test_dirty_worktree_and_interrupted_release_preserve_student_workspace(decision_case, monkeypatch):
    client,pid,repo,_ = move_to_round_four(decision_case)
    original_head = commit(repo,'HEAD')
    instance = trigger(client,pid).json()
    event_path = path(pid)
    prefix = f'{event_path}/{instance["id"]}/contract-previews'
    basis = client.get(event_path).json()['basis']
    preview_result = client.post(prefix,json={'expected_basis':basis})
    assert preview_result.status_code == 201
    endpoint = f'{prefix}/{preview_result.json()["preview_id"]}/apply'
    payload = {'expected_basis':basis,'confirmed':True,'request_id':'contract-interruption'}
    student_file = repo/'learner_notes.py'
    student_file.write_text('NOTE = "student work"\n',encoding='utf-8')
    assert client.post(endpoint,json=payload).status_code == 409
    assert student_file.read_text(encoding='utf-8') == 'NOTE = "student work"\n'
    assert commit(repo,'HEAD') == original_head
    student_file.unlink()

    original_git = decision_release.git
    def fail_release(project, *args):
        if args[0] == 'update-ref':
            raise VersionConflict('模拟发布中断')
        return original_git(project,*args)

    with monkeypatch.context() as temporary:
        temporary.setattr(decision_release,'git',fail_release)
        assert client.post(endpoint,json=payload).status_code == 409
    assert commit(repo,'HEAD') == original_head
    assert not git(repo,'status','--porcelain').strip()
    assert not decision_release.path(repo).exists()
    assert client.post(endpoint,json=payload).status_code == 201
