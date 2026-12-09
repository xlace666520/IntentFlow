"""Persist and replay a fourth-round event against a fixed isolated checkout."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event

from sqlalchemy import select

from adapters.execution import bounded_run, snapshot
from adapters.git import commit, repository
from intentflow_core import teaching_events as events
from intentflow_core.case_adapter import ADAPTER_REGISTRY, for_case
from intentflow_core.case_contracts import for_project
from intentflow_core.models import EngineeringDraft, serialize
from intentflow_core.versioning import VersionConflict, Versioning, digest


PENDING = 'TEACHING_EVENT_RUN'
EXECUTION = 'TEACHING_EVENT_EXECUTION'
VOLATILE_FIELDS = {'pid', 'process_id', 'temp_dir', 'working_directory', 'wall_clock', 'wall_clock_timestamp'}


def normalized(value):
    if isinstance(value, dict):
        return {key:normalized(item) for key,item in value.items() if key not in VOLATILE_FIELDS}
    if isinstance(value, list):
        return [normalized(item) for item in value]
    return value


def registered_commit(service, project):
    changes = [item for item in Versioning(service.s).current_artifacts(project.id)
               if item.kind == 'ChangeRecord' and item.data.get('implementation_submitted')]
    return changes[-1].data.get('final_commit') if changes else None


def replay_contract(service, instance, fixed, historical, active):
    if not historical:
        return active
    ancestor = instance
    while ancestor is not None:
        bound = ancestor.content['resolution_basis']
        if fixed == bound['code_commit'] or fixed == ancestor.content['trigger_basis']['code_commit']:
            if bound['contract_hash'] == active.get('contract_hash'):
                return active
            project = service.project(instance.project_id)
            inherited = project.details['decision_contracts']['4']
            if bound['contract_hash'] == inherited['contract_hash']:
                return inherited
        previous = ancestor.content['predecessor_id']
        ancestor = events.event_instance(service, instance.project_id, previous) if previous else None
    raise VersionConflict('该固定提交未绑定可追溯的历史维护合同')


def prepare(service, pid, instance_id, fixed, expected, request_id, historical):
    project, _ = events.scope(service, pid, writable=not historical)
    instance = events.event_instance(service, pid, instance_id)
    previous = service.s.scalar(select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
        EngineeringDraft.kind.in_((PENDING, EXECUTION)), EngineeringDraft.content['instance_id'].as_string() == instance_id,
        EngineeringDraft.content['request_id'].as_string() == request_id))
    fingerprint = digest({'fixed_commit':fixed, 'expected_basis':expected, 'historical':historical})
    if previous:
        if previous.content['request_hash'] != fingerprint:
            raise VersionConflict('重放请求编号已用于不同的执行输入')
        return serialize(previous), False
    current = events.basis(service, project)
    if current != expected:
        raise VersionConflict('执行依据已变化，请刷新事件记录')
    if not historical:
        if instance.content['status'] in {'SUPERSEDED','STALE'} or instance.content['resolution_basis']['contract_hash'] != current['contract_hash']:
            raise VersionConflict('请先切换到当前有效的事件')
        bound = instance.content['resolution_basis']
        if any(current[key] != bound[key] for key in ('baseline_id','generation','iteration_id')):
            raise VersionConflict('事件处置依据已变化，请重新绑定')
        if registered_commit(service, project) != fixed:
            raise VersionConflict('请选择当前已登记的固定最终提交')
    adapter = for_case(project)
    definitions, _, _ = events.resources(service.root, adapter.case_id)
    event = definitions[instance.content['event_id']]
    contract = replay_contract(service, instance, fixed, historical, for_project(project))
    if event['requires_contract_revision'] and not contract.get('maintenance_revision') and not historical:
        raise VersionConflict('请先确认并发布本事件维护合同')
    repo = repository(project.repository)
    if commit(repo, fixed) != fixed:
        raise ValueError('执行需要完整的固定提交编号')
    siblings = service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
        EngineeringDraft.kind.in_((PENDING, EXECUTION)), EngineeringDraft.content['instance_id'].as_string() == instance_id)).all()
    number = max((item.content['execution_no'] for item in siblings), default=0) + 1
    specification = {key:event[key] for key in ('fixture_id','fixture_hash','logical_time','seed','required_checks')}
    specification['maintenance_revision'] = contract.get('maintenance_revision')
    value = {'instance_id':instance_id, 'execution_no':number, 'request_id':request_id, 'request_hash':fingerprint,
             'mode':'historical_diagnostic' if historical else 'current', 'status':'RUNNING', 'fixed_commit':fixed,
             'basis':current, 'contract_hash':contract['contract_hash'], 'input_hash':digest(specification),
             'logical_time':event['logical_time'], 'seed':event['seed'], 'state_digest_version':'norm-state-v1',
             'specification':specification, 'case_id':adapter.case_id}
    row = EngineeringDraft(project_id=pid, baseline_id=current['baseline_id'], kind=PENDING, status='RUNNING', content=value)
    service.s.add(row)
    service.s.flush()
    resolution = instance.content.get('latest_resolution')
    needs_resolution = instance.status == 'OPEN' or (resolution and resolution['fixed_commit'] != fixed)
    if not historical and needs_resolution:
        instance.status = 'IN_PROGRESS'
        instance.content = {**instance.content,'status':'IN_PROGRESS'}
    return serialize(row), True


def run(root, data_root, repo, record):
    content = record['content']
    temp_root = Path(data_root) / 'event-replays'
    temp_root.mkdir(parents=True, exist_ok=True)
    result = None
    try:
        with TemporaryDirectory(prefix='event-', dir=temp_root) as scratch:
            case = Path(scratch) / 'case'
            snapshot(repo, content['fixed_commit'], case, allowed_destination_root=temp_root)
            adapter = ADAPTER_REGISTRY.get(content.get('case_id','property-management'))
            if not adapter:
                raise ValueError('未登记的维护重放适配器')
            runner = adapter.event_runner(root)
            process = bounded_run([sys.executable,'-B',str(runner),str(case),json.dumps(content['specification'])],
                                  case, Event(), timeout=30, allowed_root=temp_root)
            if process['execution_status'] == 'TIMEOUT':
                return failed('隔离重放超时。', 'INTERRUPTED')
            if process['exit_code'] != 0:
                return failed('隔离执行未完成，请核对当前实现和事件合同。')
            result = json.loads(process['output'].strip().splitlines()[-1])
            checks = result['checks']
            if not isinstance(result['state'], dict) or set(checks) != set(content['specification']['required_checks']) or any(
                    type(passed) is not bool for passed in checks.values()):
                return failed('隔离执行记录格式无效。')
    except (ValueError, RuntimeError, OSError, IndexError, TypeError, KeyError):
        return failed('无法生成完整的隔离重放记录。')
    summary = {'normalized_state': normalized(result['state']), 'check_results': checks,
               'corrupt_file_preserved': result['corrupt_file_preserved'], 'restore_result': result['restore_result']}
    return {**summary, 'output_hash': digest(summary), 'status': 'SUCCEEDED' if all(checks.values()) else 'FAILED',
            'error_summary': '' if all(checks.values()) else '当前提交未通过事件检查。'}


def failed(message, status='FAILED'):
    return {'status':status, 'output_hash':None, 'normalized_state':None, 'check_results':{},
            'corrupt_file_preserved':None, 'restore_result':None, 'error_summary':message}


def complete(session, row, result):
    if row.kind != PENDING or row.status != 'RUNNING':
        raise VersionConflict('此重放已经结束')
    row.kind = EXECUTION
    row.status = result['status']
    row.content = {**row.content, **result}
    session.flush()
    return serialize(row)


def recover_interrupted(session):
    rows = session.scalars(select(EngineeringDraft).where(EngineeringDraft.kind == PENDING,
                                                          EngineeringDraft.status == 'RUNNING')).all()
    for row in rows:
        complete(session, row, failed('服务中断，未完成的重放不能作为验收。', 'INTERRUPTED'))
