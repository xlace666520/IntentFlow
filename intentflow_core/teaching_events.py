"""Fourth-round event catalog and project-scoped evidence release."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from sqlalchemy import select

from adapters.git import commit, repository
from intentflow_core.case_contracts import definition, for_project
from intentflow_core.decision_release import recover
from intentflow_core.models import Artifact, EngineeringDraft, TeachingRound, serialize
from intentflow_core.teaching import is_teaching_case, round_number
from intentflow_core.versioning import VersionConflict, Versioning, digest


EVENT_KIND = 'TEACHING_EVENT'


@lru_cache(maxsize=4)
def resources(root):
    directory = Path(root) / 'examples/property-management/events'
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
    definitions = {}
    chain_keys = set()
    for event in document['events']:
        identity = event['event_id']
        key = (event['option_id'], event['kind'])
        if (identity in definitions or key in chain_keys or event['round'] != 4
                or event['option_id'] not in ('A', 'B', 'C')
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
    if len(definitions) != 6:
        raise ValueError('物业维护事件目录应含三种方案各两类事件')
    return definitions, contracts, files


def scope(service, pid, *, writable=False):
    project = service.project(pid)
    if not is_teaching_case(project) or round_number(project) != 4:
        raise VersionConflict('第四轮开放后才能使用维护事件')
    round_ = service.s.get(TeachingRound, (pid, 4))
    if not round_ or (writable and round_.status != 'ACTIVE'):
        raise VersionConflict('第四轮已冻结或尚未开放')
    option = (project.details.get('decision_selection') or {}).get('option_id')
    if option not in ('A', 'B', 'C'):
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
    definitions, _, _ = resources(service.root)
    rows = service.s.scalars(event_rows(service, pid).order_by(EngineeringDraft.created_at, EngineeringDraft.id)).all()
    runs = service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
        EngineeringDraft.kind.in_((PENDING,EXECUTION))).order_by(EngineeringDraft.created_at, EngineeringDraft.id))
    return {'basis': current, 'option_id': option,
            'definitions': [{key: event[key] for key in ('event_id', 'revision', 'kind', 'title', 'summary',
                                                        'requires_contract_revision', 'required_checks')}
                            for event in definitions.values() if event['option_id'] == option],
            'instances': [serialize(row) for row in rows], 'executions': [serialize(run) for run in runs],
            'registered_commit': registered_commit(service, project)}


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
    definitions, _, files = resources(service.root)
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
