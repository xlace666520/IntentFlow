"""Fourth-round event catalog and project-scoped evidence release."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from sqlalchemy import select

from adapters.git import commit, repository
from intentflow_core.case_adapter import ADAPTER_REGISTRY, for_case
from intentflow_core.case_contracts import definition, for_project
from intentflow_core.decision_release import recover
from intentflow_core.models import Artifact, EngineeringDraft, EngineeringEvent, TeachingRound, serialize
from intentflow_core.teaching import is_teaching_case, round_number
from intentflow_core.versioning import VersionConflict, Versioning, digest


EVENT_KIND = 'TEACHING_EVENT'


@lru_cache(maxsize=4)
def resources(root, case_id='property-management'):
    adapter = ADAPTER_REGISTRY.get(case_id)
    if not adapter:
        raise ValueError('没有登记的维护事件适配器')
    directory = Path(root)/'examples'/adapter.case_id/'events'
    options = adapter.decision_options(root)
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    files = {}
    for name, expected in manifest.items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory.resolve()):
            raise ValueError('维护事件资源越出受信目录')
        text = path.read_text(encoding='utf-8')
        if hashlib.sha256(text.encode()).hexdigest() != expected:
            raise ValueError('维护事件资源版本不匹配')
        files[name] = text
    document = json.loads(files['event_definitions.json'])
    contracts = json.loads(files['maintenance_contracts_r4.json'])['contracts']
    if document.get('case_id') != case_id:
        raise ValueError('维护事件目录与案例不一致')
    definitions = {}
    chain_keys = set()
    for event in document['events']:
        identity = event['event_id']
        key = (event['option_id'], event['kind'])
        if (identity in definitions or key in chain_keys or event['round'] != 4
                or event['option_id'] not in options
                or event['kind'] not in ('business_change', 'runtime_anomaly')
                or type(event['logical_time']) is not int or type(event['seed']) is not int
                or bool(event['maintenance_contract_id']) != event['requires_contract_revision']):
            raise ValueError('维护事件定义不一致')
        revision = event['maintenance_contract_id']
        if revision and (revision not in contracts or contracts[revision]['option_id'] != event['option_id']):
            raise ValueError('维护合同与事件方案不一致')
        ids = [row['material_id'] for row in event['visible_evidence_files']]
        if not ids or len(ids) != len(set(ids)):
            raise ValueError('维护事件材料缺失或重复')
        hashes = {row['file']: manifest[row['file']] for row in event['visible_evidence_files']}
        definitions[identity] = {**event, 'case_version': document['case_version'],
                                 'fixture_hash': digest({'fixture_id': event['fixture_id'], 'materials': hashes,
                                                         'logical_time': event['logical_time'], 'seed': event['seed']})}
        chain_keys.add(key)
    if len(definitions) != len(options)*2:
        raise ValueError('维护事件目录应含每种可选方案的两类事件')
    return definitions, contracts, files


def scope(service, pid, *, writable=False):
    project = service.project(pid)
    if not is_teaching_case(project) or round_number(project) != 4:
        raise VersionConflict('第四轮开放后才能使用维护事件')
    round_ = service.s.get(TeachingRound, (pid, 4))
    if not round_ or (writable and round_.status != 'ACTIVE'):
        raise VersionConflict('第四轮已冻结或尚未开放')
    option = (project.details.get('decision_selection') or {}).get('option_id')
    adapter = for_case(project)
    if not adapter or option not in adapter.decision_options(service.root):
        raise VersionConflict('请使用已完成第三轮方案选择的第四轮项目')
    return project, option


def basis(service, project):
    code = repository(project.repository)
    current = Versioning(service.s).ensure(project.id)
    contract = for_project(project)
    return {'project_id': project.id, 'round': 4, 'baseline_id': current.baseline_id, 'generation':current.generation,
            'iteration_id': current.iteration_id, 'contract_hash': contract.get('contract_hash') or digest(definition(4)),
            'code_commit': commit(code, 'HEAD')}


def event_rows(service, pid):
    return select(EngineeringDraft).where(EngineeringDraft.project_id == pid, EngineeringDraft.kind == EVENT_KIND)


def event_instance(service, pid, event_id):
    row = service.s.scalar(event_rows(service, pid).where(EngineeringDraft.id == event_id))
    if not row:
        raise ValueError('本项目没有该维护事件')
    return row


def list_events(service, pid):
    from intentflow_core.teaching_event_replay import EXECUTION, PENDING, registered_commit

    project, option = scope(service, pid)
    recover(service.s, repository(project.repository), pid)
    current = basis(service, project)
    definitions, _, _ = resources(service.root, for_case(project).case_id)
    rows = service.s.scalars(event_rows(service, pid).order_by(EngineeringDraft.created_at, EngineeringDraft.id)).all()
    runs = service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
        EngineeringDraft.kind.in_((PENDING,EXECUTION))).order_by(EngineeringDraft.created_at, EngineeringDraft.id))
    return {'basis': current, 'option_id': option,
            'definitions': [{key: event[key] for key in ('event_id', 'revision', 'kind', 'title', 'summary',
                                                        'requires_contract_revision', 'required_checks')}
                            for event in definitions.values() if event['option_id'] == option],
            'instances': [projected(row, current) for row in rows], 'executions': [serialize(run) for run in runs],
            'registered_commit': registered_commit(service, project),
            'required_checks': completion_checks(service, project, current['code_commit'], current)}


def publish_evidence(service, project, event, files):
    ids = []
    for evidence in event['visible_evidence_files']:
        existing = service.s.scalar(select(Artifact.id).where(Artifact.project_id == project.id, Artifact.kind == 'Evidence',
            Artifact.data['material_id'].as_string() == evidence['material_id'], Artifact.data['teaching_round'].as_integer() == 4))
        if existing:
            ids.append(existing)
            continue
        content = files[evidence['file']]
        artifact = service.put(project.id, 'Evidence', evidence['title'], {
            'type': 'Document', 'content': content, 'origin': 'events/' + evidence['file'], 'teaching_round': 4,
            'material_id': evidence['material_id'], 'material_version': evidence['version'],
            'source_label': evidence['source_label'], 'evidence_kind': evidence['evidence_kind'],
            'material_hash': hashlib.sha256(content.encode()).hexdigest(), 'line_count': len(content.splitlines()),
        }, actor='teaching-event')
        ids.append(artifact.id)
    return ids


def trigger(service, pid, event_id, revision, expected, request_id):
    project, option = scope(service, pid, writable=True)
    recover(service.s, repository(project.repository), pid)
    definitions, _, files = resources(service.root, for_case(project).case_id)
    event = definitions.get(event_id)
    if not event or event['revision'] != revision or event['option_id'] != option:
        raise VersionConflict('事件定义或方案已变化，请重新读取第四轮事件目录')
    key = f'{event_id}:{revision}'
    fingerprint = digest({'event_id': event_id, 'definition_revision': revision, 'expected_basis': expected})
    rows = event_rows(service, pid)
    prior = service.s.scalar(rows.where(EngineeringDraft.content['trigger_request_id'].as_string() == request_id))
    prior = prior or service.s.scalar(rows.where(EngineeringDraft.content['trigger_key'].as_string() == key,
                                                EngineeringDraft.content['predecessor_id'].as_string().is_(None)))
    if prior:
        if prior.content['trigger_hash'] != fingerprint:
            raise VersionConflict('事件已按不同依据触发，请在事件链继续处置')
        return serialize(prior), False
    current = basis(service, project)
    if expected != current:
        raise VersionConflict('事件依据已变化，请重新核对第四轮状态')
    evidence = publish_evidence(service, project, event, files)
    item = EngineeringDraft(project_id=pid, baseline_id=current['baseline_id'], kind=EVENT_KIND, status='OPEN', content={
        'event_id': event_id, 'definition_revision': revision, 'chain_key': f'{option}:{event["kind"]}', 'trigger_key': key,
        'trigger_request_id': request_id, 'trigger_hash': fingerprint,
        'trigger_basis': {**current, 'evidence_artifact_ids': evidence}, 'resolution_basis': current,
        'status': 'OPEN', 'predecessor_id': None, 'successor_id': None, 'opened_evidence_artifact_ids': evidence,
        'latest_resolution': None,
    })
    service.s.add(item)
    service.s.flush()
    Versioning(service.s).event(pid, 'TEACHING_EVENT_TRIGGERED', {'event_id': event_id, 'instance_id': item.id, 'basis': current})
    return serialize(item), True


def create_successor(service, predecessor, current):
    content = deepcopy(predecessor.content)
    content.update(trigger_request_id=None, resolution_basis=current, status='OPEN', predecessor_id=predecessor.id,
                   successor_id=None, latest_resolution=None)
    item = EngineeringDraft(project_id=predecessor.project_id, baseline_id=current['baseline_id'],
                            kind=EVENT_KIND, status='OPEN', content=content)
    service.s.add(item)
    service.s.flush()
    predecessor.content = {**predecessor.content, 'status':'SUPERSEDED', 'successor_id':item.id}
    predecessor.status = 'SUPERSEDED'
    service.s.flush()
    return item


def projected(row, current):
    value = serialize(row)
    bound = row.content['resolution_basis']
    changed = any(current[key] != bound[key] for key in ('baseline_id','generation','iteration_id','contract_hash'))
    if not row.content['successor_id'] and changed:
        value['status'] = 'STALE'
        value['content'] = {**value['content'], 'status':'STALE'}
    return value


def completed_execution(service, row, fixed, current):
    resolution = row.content.get('latest_resolution')
    return (row.status == 'RESOLVED' and resolution and fixed and resolution['fixed_commit'] == fixed
            and resolution['contract_hash'] == current['contract_hash']
            and all(resolution['basis'][key] == current[key] for key in ('baseline_id','generation','iteration_id')))


def completion_checks(service, project, head, current=None):
    if round_number(project) != 4:
        return []
    rows = service.s.scalars(event_rows(service, project.id)).all()
    if not rows:
        return []
    from intentflow_core.teaching_event_replay import registered_commit
    registered = registered_commit(service, project)
    option = project.details['decision_selection']['option_id']
    current = current or basis(service, project)
    definitions, _, _ = resources(service.root, for_case(project).case_id)
    terminals = {row.content['event_id']:row for row in rows if not row.content['successor_id']}
    result = []
    for event in definitions.values():
        if event['option_id'] != option:
            continue
        row = terminals.get(event['event_id'])
        passed = bool(row and head == registered and completed_execution(service, row, registered, current))
        result.append({'id':event['event_id'], 'label':f"已处置维护事件：{event['title']}", 'passed':passed})
    return result


def previous_action(service, pid, action, request_id, fingerprint):
    row = service.s.scalar(select(EngineeringEvent).where(EngineeringEvent.project_id == pid,
        EngineeringEvent.kind == action, EngineeringEvent.details['request_id'].as_string() == request_id))
    if row and row.details['payload_hash'] != fingerprint:
        raise VersionConflict('该操作编号已使用其他事件依据或内容')
    return row.details['result'] if row else None


def rebase(service, pid, instance_id, expected, reason, request_id):
    project, _ = scope(service, pid, writable=True)
    fingerprint = digest({'instance_id':instance_id,'basis':expected,'reason':reason})
    previous = previous_action(service, pid, 'TEACHING_EVENT_REBASED', request_id, fingerprint)
    if previous:
        return previous
    if len(reason.strip()) < 10:
        raise ValueError('请填写至少十字的重新绑定理由')
    current = basis(service, project)
    row = event_instance(service, pid, instance_id)
    if (expected != current or projected(row,current)['status'] != 'STALE'
            or row.content['resolution_basis']['contract_hash'] != current['contract_hash']):
        raise VersionConflict('只有同合同下依据过期的事件可以重新绑定')
    row.content = {**row.content, 'resolution_basis':current, 'status':'OPEN', 'latest_resolution':None}
    row.status = 'OPEN'
    result = serialize(row)
    Versioning(service.s).event(pid,'TEACHING_EVENT_REBASED', {'instance_id':row.id, 'request_id':request_id,
        'payload_hash':fingerprint, 'reason':reason.strip(), 'result':result})
    return result


def resolve(service, pid, instance_id, execution_id, expected, explanation, request_id):
    from intentflow_core.teaching_event_replay import EXECUTION, registered_commit

    project, _ = scope(service, pid, writable=True)
    fingerprint = digest({'instance_id':instance_id,'execution_id':execution_id,'basis':expected,'explanation':explanation})
    previous = previous_action(service,pid,'TEACHING_EVENT_RESOLVED',request_id,fingerprint)
    if previous:
        return previous
    if len(explanation.strip()) < 20:
        raise ValueError('请填写至少二十字的处置说明')
    current = basis(service, project)
    row = event_instance(service, pid, instance_id)
    execution = service.s.get(EngineeringDraft, execution_id)
    if (not execution or execution.project_id != pid or execution.kind != EXECUTION
            or execution.content['instance_id'] != instance_id or execution.content['mode'] != 'current'):
        raise ValueError('历史诊断或其他事件的运行记录不能用于处置确认')
    if current != expected or projected(row,current)['status'] not in {'OPEN','IN_PROGRESS'}:
        raise VersionConflict('事件处置依据或状态已变化')
    record = execution.content
    required = set(resources(service.root, for_case(project).case_id)[0][row.content['event_id']]['required_checks'])
    if (record['status'] != 'SUCCEEDED' or set(record['check_results']) != required or not all(record['check_results'].values())):
        raise ValueError('本次重放仍有未通过的必要检查')
    if (record['basis'] != current or record['fixed_commit'] != registered_commit(service,project)
            or record['fixed_commit'] != current['code_commit'] or record['contract_hash'] != current['contract_hash']):
        raise VersionConflict('当前固定提交或合同与重放记录不一致')
    resolution = {'execution_id':execution_id, 'fixed_commit':record['fixed_commit'], 'contract_hash':record['contract_hash'],
                  'basis':current, 'explanation':explanation.strip()}
    row.status = 'RESOLVED'
    row.content = {**row.content, 'status':'RESOLVED', 'latest_resolution':resolution}
    result = serialize(row)
    Versioning(service.s).event(pid,'TEACHING_EVENT_RESOLVED', {'instance_id':row.id, 'request_id':request_id,
        'payload_hash':fingerprint, 'resolution':resolution, 'result':result})
    return result
