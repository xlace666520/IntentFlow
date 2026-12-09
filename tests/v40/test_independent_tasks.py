"""Independent challenge API tests use private fixture projects and Git snapshots."""
from pathlib import Path
import shutil

from fastapi.testclient import TestClient
import pytest

from adapters.git import commit, git
from apps.api.main import create_app
from intentflow_core import independent_tasks
from intentflow_core.case_adapter import ADAPTER_REGISTRY
from intentflow_core.models import TeachingRound
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning
from sqlalchemy.orm import sessionmaker


ROOT = Path(__file__).resolve().parents[2]
PROPERTY = 'property-management'
CAMPUS = 'campus-enrollment'
DRAFT = {
    'symptom': '观察到项目结果偏离约定。',
    'hypothesis': '首先检查状态恢复前后值是否一致。',
    'evidence_refs': [],
    'change_scope': '只检查课程允许变更的业务模块。',
    'verification_plan': '重放异常样本，复跑权限及业务回归。',
}


def save_commit(folder, label):
    git(folder, 'add', '--', '.')
    git(folder, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@invalid', 'commit', '-m', label)
    return commit(folder, 'HEAD')


@pytest.fixture
def build_project(tmp_path):
    data = tmp_path / 'data'
    app = create_app(data_root=data)
    factory = sessionmaker(app.state.engine)

    def build(case_id=PROPERTY, option='C', *, frozen=True):
        adapter = ADAPTER_REGISTRY[case_id]
        assert adapter is not None, f'{case_id} adapter is not installed'
        with factory.begin() as session:
            service = Service(session, data, ROOT)
            project = adapter.create_case_project(service, None, None, None, {})
            folder = Path(project.repository)
            if frozen:
                for number in range(1, 5):
                    branch = option if number >= 3 else None
                    for name, source in adapter.reference_files(ROOT, number, branch).items():
                        target = folder / name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_text(source, encoding='utf-8')
                    round_tests = getattr(adapter, 'round_test_source', None)
                    source = round_tests(ROOT, number) if round_tests else ROOT / 'intentflow_core/teaching_tests' / f'test_round{number:02d}.py'
                    if source.is_file():
                        shutil.copy2(source, folder / 'tests' / source.name)
                if option != 'A' and hasattr(adapter, 'decision_resource_files'):
                    for name, source in adapter.decision_resource_files(ROOT, option).items():
                        (folder / name).write_text(source, encoding='utf-8')
                elif option != 'A':
                    shutil.copy2(ROOT / 'intentflow_core/teaching_tests' / f'test_option_{option}.py', folder / 'tests')
                head = save_commit(folder, '完成四轮练习')
                basis = Versioning(session).ensure(project.id).baseline_id
                for number in range(1, 5):
                    row = session.get(TeachingRound, (project.id, number))
                    row.status = 'COMPLETED'
                    row.snapshot = {'code_commit': head, 'baseline_id': basis, 'artifact_ids': [], 'checks': []}
                contract = adapter.compile_decision_contract(option, 4)
                project.details = {**project.details, 'teaching_round': 4, 'teaching_round_status': 'COMPLETED',
                                   'decision_contracts': {'4': contract}}
            return f'/api/projects/{project.id}/independent-tasks', folder, project.id

    return TestClient(app), build, factory


def create(client, url):
    before = client.get(url).json()
    payload = {'confirmed': True, 'request_id': 'creation-fixture-request',
               'expected_basis': before['expected_basis'],
               'task_definition_id': before['task_definitions'][0]['task_definition_id']}
    response = client.post(url, json=payload)
    assert response.status_code == 201, response.text
    task = response.json()
    repeated = client.post(url, json=payload)
    assert repeated.status_code == 200 and repeated.json()['id'] == task['id']
    return task


def task_draft(task):
    return {**DRAFT, 'evidence_refs': [task['allowed_materials'][0]['id']]}


def test_independent_task_refused_with_409_until_all_four_rounds_frozen(build_project):
    client, build, _ = build_project
    url, _, _ = build(frozen=False)
    payload = client.get(url).json()
    assert payload['eligible'] is False
    response = client.post(url, json={'task_definition_id': 'IND-PROP-01',
                           'expected_basis': payload['expected_basis'], 'confirmed': True,
                           'request_id': 'creation-fixture-request'})
    assert response.status_code == 409


def test_tiered_hints_preserve_pre_hint_initial_answer_and_audit_trail(build_project):
    client, build, _ = build_project
    url, origin, _ = build()
    task = create(client, url)
    url += '/' + task['id']
    assert Path(task['repository']) != origin
    assert not (Path(task['repository']) / 'independent-tasks').exists()
    assert task['hints'] == []
    first = client.put(url + '/draft', json=task_draft(task))
    assert first.status_code == 200
    out_of_order = client.post(url + '/hints', json={'level': 2, 'confirmed': True, 'request_id': 'too-early'})
    assert out_of_order.status_code == 409
    help_request = {'level': 1, 'confirmed': True, 'request_id': 'hint-fixture-one'}
    helped = client.post(url + '/hints', json=help_request)
    assert helped.status_code == 201, helped.text
    assert helped.json()['hints'][0]['head'] == task['baseline_commit']
    assert helped.json()['hints'][0]['hypothesis_snapshot']['hypothesis'] == DRAFT['hypothesis']
    again = client.post(url + '/hints', json=help_request)
    assert again.status_code == 200 and len(again.json()['hints']) == 1
    revised = client.put(url + '/draft', json={**task_draft(task), 'hypothesis': '复验后改用边界值和恢复路径对照。'}).json()
    assert revised['initial_pre_hint_submission']['hypothesis'] == DRAFT['hypothesis']
    assert len(revised['post_hint_revisions']) == 1
    for level, kind in ((2, 'method_hint'), (3, 'reference_outline')):
        response = client.post(url + '/hints', json={'level': level, 'confirmed': True, 'request_id': f'hint-fixture-{level}'})
        assert response.status_code == 201
        latest = response.json()['hints'][-1]
        assert latest['kind'] == kind and latest['level'] == level
        assert latest['hypothesis_snapshot']['hypothesis'] == revised['draft']['hypothesis']
    exported = client.get(url + '/export')
    assert exported.status_code == 200
    assert 'author_secret' not in exported.text and 'PROP-V' not in exported.text


def test_task_workspace_is_isolated_and_never_mutates_frozen_four_rounds(build_project):
    client, build, factory = build_project
    url, origin, pid = build()
    head = commit(origin, 'HEAD')
    with factory() as session:
        before = [session.get(TeachingRound, (pid, n)).snapshot for n in range(1, 5)]
    source_bytes = {path: path.read_bytes() for path in origin.glob('*.py')}
    task = create(client, url)
    target = Path(task['repository'])
    (target / 'tests/test_permissions.py').write_text('', encoding='utf-8')
    attempted = save_commit(target, '错误修改受保护测试')
    response = client.post(f'{url}/{task["id"]}/verify-and-run',
                           json={'final_commit': attempted, 'request_id': 'verify-protection'})
    assert response.status_code == 201 and response.json()['status'] == 'FAILED'
    assert response.json()['groups'][0]['id'] == 'scope'
    restarted = TestClient(create_app(data_root=origin.parent.parent))
    recovered = restarted.get(f'{url}/{task["id"]}').json()
    assert recovered['repository'] == task['repository']
    assert recovered['verifications'][-1]['status'] == 'FAILED'
    assert commit(origin, 'HEAD') == head and not git(origin, 'status', '--porcelain').strip()
    assert {path: path.read_bytes() for path in origin.glob('*.py')} == source_bytes
    with factory() as session:
        assert [session.get(TeachingRound, (pid, n)).snapshot for n in range(1, 5)] == before


@pytest.mark.parametrize(('case_id', 'option', 'index'), [
    (PROPERTY, 'A', 0), (PROPERTY, 'B', 1), (PROPERTY, 'C', 2),
    (CAMPUS, 'M', 0), (CAMPUS, 'M', 1), (CAMPUS, 'M', 2), (CAMPUS, 'Q', 1),
])
def test_independent_fault_requires_a_verified_fixed_commit(build_project, monkeypatch, case_id, option, index):
    if ADAPTER_REGISTRY[case_id] is None:
        pytest.skip('requires the integrated campus adapter')
    client, build, _ = build_project
    url, origin, pid = build(case_id, option)
    assert not (origin / 'independent-tasks').exists()
    monkeypatch.setattr(independent_tasks, 'choose_variant', lambda *_: index)
    task = create(client, url)
    url += '/' + task['id']
    workspace = Path(task['repository'])
    assert not git(workspace, 'remote').strip()
    assert git(workspace, 'rev-list', '--count', 'HEAD').strip() == '1'

    initial_response = client.post(url + '/verify-and-run',
        json={'final_commit': task['baseline_commit'], 'request_id': 'verify-fault-before-fix'})
    assert initial_response.status_code == 201, initial_response.text
    unresolved = initial_response.json()
    assert unresolved['status'] == 'FAILED'
    assert next(group for group in unresolved['groups'] if group['id'] == 'challenge')['passed'] is False
    assert client.post(url + '/submit', json={'verification_id': unresolved['id'],
        'final_commit': task['baseline_commit'], 'reflection': '故障检查失败，暂时不具备提交条件。',
        'request_id': 'submission-unverified'}).status_code == 409
    assert client.put(url + '/draft', json=task_draft(task)).status_code == 200

    repaired = [name for name in independent_tasks.BUSINESS_FILES[case_id]
                if (origin / name).read_text(encoding='utf-8') != (workspace / name).read_text(encoding='utf-8')]
    assert len(repaired) == 1
    shutil.copy2(origin / repaired[0], workspace / repaired[0])
    fixed = save_commit(workspace, '修复工作副本的业务问题')
    assert fixed != task['baseline_commit']
    verified_response = client.post(url + '/verify-and-run',
        json={'final_commit': fixed, 'request_id': 'verify-fixed-commit'})
    assert verified_response.status_code == 201, verified_response.text
    verified = verified_response.json()
    assert verified['status'] == 'PASSED', verified
    assert all(group['passed'] for group in verified['groups'])
    submitted_response = client.post(url + '/submit', json={'verification_id': verified['id'], 'final_commit': fixed,
        'reflection': '复验中先确认模拟问题确实出现，再复跑所有保护行为和保存恢复检查。',
        'request_id': 'submission-fixed-commit'})
    assert submitted_response.status_code == 201, submitted_response.text
    submitted = submitted_response.json()
    assert submitted['status'] == 'SUBMITTED'
    assert submitted['final_verified_submission']['final_commit'] == fixed
    assert submitted['initial_pre_hint_submission']['hypothesis'] == DRAFT['hypothesis']


def test_student_payloads_only_contain_requested_help(build_project, monkeypatch):
    client, build, _ = build_project
    url, _, _ = build()
    provider_calls = []

    class UnexpectedProvider:
        def suggest(self, skill, inputs):
            provider_calls.append(inputs)
            raise AssertionError('Independent practice must not ask a model for an answer')

    monkeypatch.setattr(Service, 'project_provider', lambda *args: UnexpectedProvider())
    task = create(client, url)
    task_url = f'{url}/{task["id"]}'
    responses = [client.get(url), client.get(task_url), client.get(task_url + '/export')]
    first_help = client.post(task_url + '/hints', json={'level': 1, 'confirmed': True, 'request_id': 'no-first-answer'})
    assert first_help.status_code == 201
    assert first_help.json()['requested_help_before_initial'] is True
    assert first_help.json()['initial_pre_hint_submission'] is None
    assert first_help.json()['hints'][0]['hypothesis_snapshot'] is None
    responses.extend((first_help, client.get(task_url + '/export')))
    project_url = url.removesuffix('/independent-tasks')
    responses.extend((client.get(project_url + '/context'), client.get(project_url + '/engineering/drafts')))
    suggestion = client.post(project_url + '/workflow/project-context/runs', json={'mode': 'llm'})
    assert suggestion.status_code in {400, 409}, suggestion.text
    assert not provider_calls
    for visible in responses:
        assert visible.is_success
        assert 'author_secret' not in visible.text
        assert 'PROP-V1-' not in visible.text and 'PROP-V2-' not in visible.text and 'PROP-V3-' not in visible.text
        assert '三级帮助' not in visible.text and '二级帮助' not in visible.text


def test_restart_marks_incomplete_verification_interrupted(build_project):
    client, build, factory = build_project
    url, origin, pid = build()
    task = create(client, url)
    task_url = f'{url}/{task["id"]}'
    pending = {'final_commit': task['baseline_commit'], 'request_id': 'interrupted-verification'}
    data = origin.parent.parent
    with factory.begin() as session:
        service = Service(session, data, ROOT)
        row = independent_tasks.route_task(service, pid, task['id'])
        started, specification = independent_tasks.begin_verification(service, row, pending)
        assert started['status'] == 'RUNNING' and specification is not None
    with TestClient(create_app(data_root=data)) as restarted:
        response = restarted.post(task_url + '/verify-and-run', json=pending)
        assert response.status_code == 200
        assert response.json()['status'] == 'INTERRUPTED'
        assert response.json()['groups'] == []
        assert restarted.get(task_url).json()['repository'] == task['repository']
