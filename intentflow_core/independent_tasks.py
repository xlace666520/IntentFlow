"""Four-round independent teaching challenges and their process evidence."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event

from sqlalchemy import event, select

from adapters.execution import bounded_run, snapshot
from adapters.git import commit, git, repository
from intentflow_core.case_adapter import ADAPTER_REGISTRY, for_case
from intentflow_core.case_contracts import command
from intentflow_core.independent_fixtures import BUSINESS_FILES, inject
from intentflow_core.models import EngineeringDraft, TeachingRound, now, uid
from intentflow_core.teaching_verification import LEARNER_COMMAND, execution_contract
from intentflow_core.versioning import VersionConflict, digest


TASK = 'INDEPENDENT_TASK'
HINT = 'INDEPENDENT_TASK_HINT'
REVISION = 'INDEPENDENT_TASK_REVISION'
RUNNING = 'INDEPENDENT_TASK_RUN'
VERIFICATION = 'INDEPENDENT_TASK_VERIFICATION'
SUBMISSION = 'INDEPENDENT_TASK_SUBMISSION'
PUBLIC_PACK_FIELDS = ('title', 'scenario_notice', 'symptom_report', 'allowed_materials')
GROUPS = (
    ('permissions', '角色权限保护', command('test_permissions.py')),
    ('invariants', '状态及恢复不变量', command('test_invariants.py')),
    ('regression', '四轮已释放的验收与回归', command('test_*.py')),
)


def pack_for(service, project):
    adapter = for_case(project)
    if not adapter or adapter.case_id not in BUSINESS_FILES:
        return None, None
    path = service.root / 'examples' / adapter.case_id / 'independent-tasks' / 'task_pack.json'
    pack = json.loads(path.read_text(encoding='utf-8'))
    if pack['case_id'] != adapter.case_id or pack['min_frozen_rounds'] != 4:
        raise ValueError('独立挑战题包身份不匹配。')
    return adapter, pack


def basis(service, pid):
    rows = service.s.scalars(select(TeachingRound).where(TeachingRound.project_id == pid)
                            .order_by(TeachingRound.number)).all()
    frozen = [{'number': row.number, 'revision': row.revision,
               'snapshot_hash': digest(row.snapshot)} for row in rows
              if row.status == 'COMPLETED' and row.snapshot.get('baseline_id') and row.snapshot.get('code_commit')]
    ready = [row['number'] for row in frozen] == [1, 2, 3, 4]
    return {'frozen_rounds': frozen, 'code_commit': rows[-1].snapshot['code_commit'] if ready else None,
            'baseline_id': rows[-1].snapshot['baseline_id'] if ready else None}, ready


def records(service, pid, kinds, task_id=None):
    query = select(EngineeringDraft).where(EngineeringDraft.project_id == pid, EngineeringDraft.kind.in_(kinds))
    if task_id is not None:
        query = query.where(EngineeringDraft.content['task_id'].as_string() == task_id)
    return query.order_by(EngineeringDraft.created_at, EngineeringDraft.id)


def duplicate(service, query, request_id, payload):
    row = service.s.scalar(query.where(EngineeringDraft.content['request_id'].as_string() == request_id))
    if row is not None and row.content['request_hash'] != digest(payload):
        raise VersionConflict('请求编号已用于不同内容。')
    return row


def workspace(service, task_id):
    boundary = service.data_root.resolve() / 'independent_repositories'
    target = boundary / task_id
    if target.resolve() != target or target.parent != boundary:
        raise ValueError('独立挑战工作副本路径已变化。')
    return target


def route_task(service, pid, task_id):
    row = service.s.get(EngineeringDraft, task_id)
    if row is None or row.kind != TASK or row.project_id != pid:
        raise ValueError('找不到此项目的独立挑战。')
    return row


def append(service, task, kind, status, content, request_id=None, payload=None):
    value = {'task_id': task.id, **content}
    if request_id:
        value.update(request_id=request_id, request_hash=digest(payload))
    row = EngineeringDraft(project_id=task.project_id, baseline_id=task.baseline_id, kind=kind,
                           status=status, content=value)
    service.s.add(row)
    service.s.flush()
    return row


def public_entry(row):
    verification = ('final_commit','groups','error_summary','started_at','finished_at')
    fields = {
        HINT: ('level','kind','title','content','requested_at','head','hypothesis_snapshot'),
        REVISION: ('symptom','hypothesis','evidence_refs','change_scope','verification_plan','saved_at','last_hint_level'),
        RUNNING:verification, VERIFICATION:verification,
        SUBMISSION: ('final_commit','verification_id','verification','reflection','submitted_at','draft',
                     'initial_pre_hint_submission','requested_help_before_initial','post_hint_revisions','hints'),
    }
    value = {key: row.content[key] for key in fields[row.kind] if key in row.content}
    return {'id': row.id, 'status': row.status, **value}


def project_task(service, task):
    histories = service.s.scalars(records(service, task.project_id, (HINT, REVISION, RUNNING, VERIFICATION, SUBMISSION),
                                          task.id)).all()
    hints = [public_entry(item) for item in histories if item.kind == HINT]
    revisions = [public_entry(item) for item in histories if item.kind == REVISION]
    runs = [public_entry(item) for item in histories if item.kind in {RUNNING, VERIFICATION}]
    submitted = next((public_entry(item) for item in histories if item.kind == SUBMISSION), None)
    path = workspace(service, task.id)
    try:
        head = commit(repository(path), 'HEAD')
    except (ValueError, OSError, subprocess.TimeoutExpired):
        head = None
    data = task.content
    initial = data.get('initial_pre_hint_submission') if hints else (
        submitted['initial_pre_hint_submission'] if submitted else data.get('draft'))
    return {'id': task.id, 'status': task.status, 'task_definition_id': data['task_definition_id'],
            **data['materials'], 'repository': str(path), 'baseline_commit': data['baseline_commit'], 'head': head,
            'draft': data.get('draft'), 'initial_pre_hint_submission': initial,
            'requested_help_before_initial': bool(hints and initial is None),
            'post_hint_revisions': revisions, 'hints': hints, 'verifications': runs,
            'final_verified_submission': submitted}


def listing(service, pid):
    _, pack = pack_for(service, service.project(pid))
    current, ready = basis(service, pid)
    rows = service.s.scalars(records(service, pid, (TASK,))).all()
    return {'eligible': bool(pack and ready), 'expected_basis': current, 'frozen_count': len(current['frozen_rounds']),
            'task_definitions': ([{'task_definition_id': pack['task_definition_id'],
                                   'title': pack['student_visible']['title']}] if pack else []),
            'tasks': [project_task(service, row) for row in rows]}


def allowed_contract(adapter, project):
    raw = adapter.contract(project, 4)
    return {key: raw[key] for key in ('option_id', 'maintenance_revision', 'contract_hash') if key in raw}


def choose_variant(pid, task_definition_id):
    return int(digest([pid, task_definition_id]), 16) % 3


def create_task(service, pid, payload):
    project = service.project(pid)
    adapter, pack = pack_for(service, project)
    current, ready = basis(service, pid)
    if not ready or not adapter:
        raise VersionConflict('四轮教学快照全部冻结后方可进入独立挑战。')
    if pack['task_definition_id'] != payload['task_definition_id']:
        raise ValueError('当前案例不提供该独立挑战。')
    query = records(service, pid, (TASK,))
    old = duplicate(service, query, payload['request_id'], payload)
    if old:
        return project_task(service, old), False
    if current != payload['expected_basis']:
        raise VersionConflict('四轮冻结依据已变化，请刷新。')
    if service.s.scalar(query):
        raise VersionConflict('本项目已有独立挑战，请继续使用已有工作副本。')
    task_id = uid()
    target = workspace(service, task_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    original = repository(project.repository)
    contract = allowed_contract(adapter, project)
    variant = choose_variant(pid, pack['task_definition_id'])

    with TemporaryDirectory(prefix='prepare-', dir=target.parent) as temp:
        pending = Path(temp) / 'working'
        snapshot(original, current['code_commit'], pending, allowed_destination_root=temp)
        copied_pack = pending / 'independent-tasks'
        if copied_pack.is_dir():
            shutil.rmtree(copied_pack)
        option = contract.get('option_id', 'A')
        inject(pending, adapter.case_id, variant, option)
        git(pending, 'init', '-b', 'main')
        git(pending, 'add', '-f', '--', '.')
        git(pending, '-c', 'user.name=IntentFlow', '-c', 'user.email=local@intentflow.invalid',
            'commit', '-m', '初始化独立排障工作副本')
        initial = commit(pending, 'HEAD')
        pending.rename(target)

    def rollback(_session):
        if target.resolve() == target and target.is_dir():
            shutil.rmtree(target, ignore_errors=True)

    event.listen(service.s, 'after_rollback', rollback, once=True)
    materials = {key: pack['student_visible'][key] for key in PUBLIC_PACK_FIELDS}
    task = EngineeringDraft(id=task_id, project_id=pid, baseline_id=current['baseline_id'], kind=TASK, status='OPEN',
                            content={'task_definition_id': pack['task_definition_id'], 'materials': materials,
                                     'baseline_commit': initial, 'case_id': adapter.case_id, 'contract': contract,
                                     'basis': current, 'request_id': payload['request_id'], 'request_hash': digest(payload)})
    service.s.add(task)
    service.s.flush()
    return project_task(service, task), True


def require_open(task):
    if task.status != 'OPEN':
        raise VersionConflict('此独立挑战已提交。')


def save_draft(service, task, draft):
    require_open(task)
    if not all(draft[key].strip() for key in ('symptom', 'hypothesis', 'change_scope', 'verification_plan')):
        raise ValueError('请填写现象、假设、修改范围和验证计划。')
    allowed = {row['id'] for row in task.content['materials']['allowed_materials']}
    if len(set(draft['evidence_refs']))!=len(draft['evidence_refs']) or not set(draft['evidence_refs']) <= allowed:
        raise ValueError('只可引用此任务开放的材料，每条材料只选一次。')
    previous = task.content.get('draft')
    if previous and all(previous[key] == value for key, value in draft.items()):
        return project_task(service, task)
    saved = {**draft, 'saved_at': now()}
    hints = service.s.scalars(records(service, task.project_id, (HINT,), task.id)).all()
    if hints:
        append(service, task, REVISION, 'RECORDED', {**saved, 'last_hint_level': len(hints)})
    task.content = {**task.content, 'draft': saved}
    return project_task(service, task)


def request_hint(service, task, payload):
    query = records(service, task.project_id, (HINT,), task.id)
    old = duplicate(service, query, payload['request_id'], payload)
    if old:
        return project_task(service, task), False
    require_open(task)
    level = payload['level']
    history = service.s.scalars(query).all()
    if level != len(history) + 1:
        raise VersionConflict('请依次申请下一级帮助。')
    _, pack = pack_for(service, service.project(task.project_id))
    hint = pack['student_visible']['tiered_hints'][str(level)]
    head = commit(repository(workspace(service, task.id)), 'HEAD')
    draft = task.content.get('draft')
    if level == 1:
        task.content = {**task.content, 'initial_pre_hint_submission': draft}
    append(service, task, HINT, 'RECORDED', {'level': level, 'kind': hint['kind'], 'title': hint['title'],
           'content': hint['content'], 'requested_at': now(), 'head': head, 'hypothesis_snapshot': draft},
           payload['request_id'], payload)
    return project_task(service, task), True


def begin_verification(service, task, payload):
    query = records(service, task.project_id, (RUNNING, VERIFICATION), task.id)
    old = duplicate(service, query, payload['request_id'], payload)
    if old:
        return public_entry(old), None
    require_open(task)
    if service.s.scalar(query.where(EngineeringDraft.status == 'RUNNING')):
        raise VersionConflict('已有固定提交正在复验。')
    repo = repository(workspace(service, task.id))
    fixed = payload['final_commit']
    if commit(repo, fixed) != fixed:
        raise ValueError('请选择任务工作副本的完整 Git 提交编号。')
    git(repo, 'merge-base', '--is-ancestor', task.content['baseline_commit'], fixed)
    if commit(repo, 'HEAD') != fixed:
        raise VersionConflict('请选择当前任务工作副本的 HEAD 提交。')
    row = append(service, task, RUNNING, 'RUNNING', {'final_commit': fixed, 'groups': [], 'error_summary': '',
                 'started_at': now()}, payload['request_id'], payload)
    return public_entry(row), {'repo': repo, 'case_id': task.content['case_id'], 'contract': task.content['contract'],
                               'baseline': task.content['baseline_commit'], 'fixed': fixed}


def verdict(group_id, title, passed):
    return {'id': group_id, 'title': title, 'status': 'PASS' if passed else 'FAIL', 'passed': passed}


def test_passed(result, *, nonempty=False):
    return (result['execution_status'] == 'FINISHED' and result['exit_code'] == 0
            and (not nonempty or ('Ran 0 tests' not in result['output'] and 'Ran ' in result['output'])))


def run_verification(root, data_root, repo, case_id, contract, baseline, fixed):
    changed = git(repo, 'diff', '--no-ext-diff', '--no-renames', '--name-only', '-z', baseline, fixed, '--')
    files = set(changed.strip('\0').split('\0')) if changed else set()
    scope_ok = all(name in BUSINESS_FILES[case_id] or name.startswith('learner_tests/') for name in files)
    groups = [verdict('scope', '保护四轮官方资源与修改范围', scope_ok)]
    if not scope_ok:
        return {'status': 'FAILED', 'groups': groups, 'error_summary': '存在超出允许范围的修改。'}

    adapter = ADAPTER_REGISTRY[case_id]
    configured = execution_contract({'acceptance_tests': []}, repo, fixed)
    required = [*GROUPS]
    if LEARNER_COMMAND in configured['acceptance_tests']:
        required.append(('learner_tests', '学生自建测试', LEARNER_COMMAND))
    temp_root = Path(data_root) / 'independent-task-executions'
    temp_root.mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(prefix='verify-', dir=temp_root) as temp:
            work = Path(temp) / 'snapshot'
            snapshot(repo, fixed, work, allowed_destination_root=temp)
            for key, title, argv in required:
                result = bounded_run([sys.executable, '-B', *argv[1:]], work, Event(), allowed_root=temp)
                groups.append(verdict(key, title, test_passed(result, nonempty=True)))
            # Copy each runner's inputs from the fixed commit again. A test can
            # modify its scratch files without changing the next replay input.
            runtime = Path(temp) / 'runtime'
            snapshot(repo, fixed, runtime, allowed_destination_root=temp)
            round_run = adapter.run_round_verification_fixture(runtime, 4, contract)
            groups.append(verdict('runtime', '四轮业务运行及保存恢复', test_passed(round_run)))
            challenge = Path(temp) / 'challenge'
            snapshot(repo, fixed, challenge, allowed_destination_root=temp)
            runner = Path(root) / 'intentflow_core/independent_fixture_runner.py'
            checked = bounded_run([sys.executable, '-B', str(runner), case_id, contract.get('option_id', 'A'),
                                   str(challenge)], challenge, Event(), allowed_root=temp)
            groups.append(verdict('challenge', '独立挑战业务重放', test_passed(checked)))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return {'status': 'FAILED', 'groups': groups, 'error_summary': '固定提交的受控复验未完成。'}
    passed = all(group['passed'] for group in groups)
    return {'status': 'PASSED' if passed else 'FAILED', 'groups': groups,
            'error_summary': '' if passed else '固定提交未通过全部验收，请核对失败分组。'}


def finish_verification(session, item, result):
    if item.kind != RUNNING or item.status != 'RUNNING':
        raise VersionConflict('这次固定提交复验已经结束。')
    item.kind = VERIFICATION
    item.status = result['status']
    item.content = {**item.content, **{key: result[key] for key in ('groups', 'error_summary')}, 'finished_at': now()}
    session.flush()
    return public_entry(item)


def recover_interrupted(session):
    pending = session.scalars(select(EngineeringDraft).where(EngineeringDraft.kind == RUNNING,
                                                            EngineeringDraft.status == 'RUNNING')).all()
    for row in pending:
        finish_verification(session, row, {'status': 'INTERRUPTED', 'groups': [],
                                          'error_summary': '服务中断，未完成的复验不能作为提交证据。'})


def submit(service, task, payload):
    query = records(service, task.project_id, (SUBMISSION,), task.id)
    old = duplicate(service, query, payload['request_id'], payload)
    if old:
        return project_task(service, task), False
    require_open(task)
    record = service.s.get(EngineeringDraft, payload['verification_id'])
    fixed = payload['final_commit']
    if (not record or record.project_id != task.project_id or record.kind != VERIFICATION
            or record.content['task_id'] != task.id or record.content['final_commit'] != fixed or record.status != 'PASSED'):
        raise VersionConflict('请选择此挑战当前固定提交的通过记录。')
    repo = repository(workspace(service, task.id))
    if commit(repo, 'HEAD') != fixed or git(repo, 'status', '--porcelain').strip():
        raise VersionConflict('提交复盘时，工作副本应干净且 HEAD 与已通过的复验提交一致。')
    reflection = payload['reflection'].strip()
    if not reflection or not task.content.get('draft'):
        raise ValueError('请保存排障判断并填写最终复盘。')
    current = project_task(service, task)
    append(service, task, SUBMISSION, 'SUBMITTED',
           {'final_commit': fixed, 'verification_id': record.id, 'verification': public_entry(record),
            'reflection': reflection, 'submitted_at': now(), 'draft': deepcopy(task.content['draft']),
            'initial_pre_hint_submission': current['initial_pre_hint_submission'],
            'requested_help_before_initial': current['requested_help_before_initial'],
            'post_hint_revisions': current['post_hint_revisions'], 'hints': current['hints']},
           payload['request_id'], payload)
    task.status = 'SUBMITTED'
    return project_task(service, task), True


def export_markdown(service, task):
    view = project_task(service, task)
    history = {key: view[key] for key in ('initial_pre_hint_submission', 'requested_help_before_initial',
               'post_hint_revisions', 'hints', 'verifications', 'final_verified_submission')}
    serialized = json.dumps(history, ensure_ascii=False, indent=2).replace('`', '\\u0060')
    return f"# {view['title']}\n\n任务编号 `{view['id']}`\n\n```json\n{serialized}\n```\n"
