"""Preview and publish a fourth-round contract while retaining earlier snapshots."""
from copy import deepcopy
import re

from sqlalchemy import select

from adapters.git import git, repository
from intentflow_core import teaching_events as events
from intentflow_core.case_adapter import for_case
from intentflow_core.decision_release import checksum, publish, recover
from intentflow_core.models import EngineeringDraft, SkillRun, serialize, uid
from intentflow_core.versioning import VersionConflict, Versioning, digest


PREVIEW = 'MAINTENANCE_CONTRACT_PREVIEW'
APPLIED = 'MAINTENANCE_CONTRACT_APPLIED'


def release_property_files(root, option):
    source = root / 'intentflow_core/teaching_tests'
    text = (source / 'test_round04_events.py').read_text(encoding='utf-8').replace('OPTION = "pending"', f'OPTION = "{option}"')
    files = {'tests/test_round04_events.py': text}
    if option == 'C':
        name = 'test_option_C.py'
        original = (source / name).read_text(encoding='utf-8')
        files['tests/' + name] = re.sub(r'(\.overdue\([^()]*?)(\))', r'\1,grace_minutes=0\2', original)
    if option == 'B':
        name = 'test_option_B.py'
        original = (source / name).read_text(encoding='utf-8')
        replacements = {
            "result='居民提出改约')": "result='居民提出改约',category='resident_time_change')",
            "result='核对后调整')": "result='核对后调整',category='urgent_dispatch')",
            "'reason':'居民提出改约'}": "'reason':'居民提出改约','category':'resident_time_change'}",
            "'reason':'核对后调整'}": "'reason':'核对后调整','category':'urgent_dispatch'}",
            'contact_at=value,result=reason)': "contact_at=value,result=reason,category='resident_time_change')",
            "contact_at=180,result='改约')": "contact_at=180,result='改约',category='resident_time_change')",
        }
        for old, new in replacements.items():
            original = original.replace(old, new)
        files['tests/' + name] = original
    return files


def preview(service, pid, instance_id, expected):
    project, option = events.scope(service, pid, writable=True)
    root = repository(project.repository)
    recover(service.s, root, pid)
    instance = events.event_instance(service, pid, instance_id)
    current = events.basis(service, project)
    if current != expected or instance.content['resolution_basis'] != current:
        raise VersionConflict('事件依据已变化，请重新读取事件')
    definitions, contracts, _ = events.resources(service.root, for_case(project).case_id)
    event = definitions[instance.content['event_id']]
    revision = event['maintenance_contract_id']
    if not revision or event['option_id'] != option or instance.content['successor_id']:
        raise ValueError('该事件不能创建维护合同预览')
    if project.details.get('maintenance_contracts', {}).get('4'):
        raise VersionConflict('第四轮维护合同已生效')
    inherited = project.details['decision_contracts']['4']
    before = deepcopy(inherited)
    files = for_case(project).maintenance_test_files(service.root, option)
    after = {**before, **deepcopy(contracts[revision]), 'maintenance_revision': revision}
    after['test_groups'] = [*before['test_groups'], {'title':'第四轮维护事件', 'pattern':'test_round04_events.py'}]
    after['resource_hashes'] = {name:checksum(text) for name,text in files.items()}
    after['contract_hash'] = digest({key:value for key,value in after.items() if key != 'contract_hash'})
    value = {'instance_id': instance_id, 'maintenance_revision': revision, 'before_contract': before, 'after_contract': after,
             'resource_hashes': after['resource_hashes'], 'check_diff': after['check_diff'], 'basis': current}
    record = EngineeringDraft(project_id=pid, baseline_id=current['baseline_id'], kind=PREVIEW, status='CONFIRMED', content=value)
    service.s.add(record)
    service.s.flush()
    return {'preview_id': record.id, **value}


def apply(service, pid, instance_id, preview_id, expected, request_id):
    project, option = events.scope(service, pid, writable=True)
    root = repository(project.repository)
    recover(service.s, root, pid)
    prior = service.s.scalar(select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
        EngineeringDraft.kind == APPLIED, EngineeringDraft.content['request_id'].as_string() == request_id))
    if prior:
        if (prior.content['instance_id'], prior.content['preview_id'], prior.content['basis']) != (instance_id, preview_id, expected):
            raise VersionConflict('此请求编号已关联另一份维护合同确认')
        return prior.content['result'], False
    candidate = service.s.get(EngineeringDraft, preview_id)
    if (not candidate or candidate.project_id != pid or candidate.kind != PREVIEW
            or candidate.content['instance_id'] != instance_id):
        raise ValueError('维护合同预览不存在或不属于此事件')
    instance = events.event_instance(service, pid, instance_id)
    current = events.basis(service, project)
    if current != expected or current != candidate.content['basis'] or instance.content['successor_id']:
        raise VersionConflict('维护合同依据已变化，请重新预览')
    if git(root, 'status', '--porcelain').strip():
        raise VersionConflict('请先保存当前仓库修改，再发布维护合同')
    if service.s.scalar(select(SkillRun.id).where(SkillRun.project_id == pid, SkillRun.status == 'GENERATING').limit(1)):
        raise VersionConflict('候选仍在生成，请等待完成后再发布合同')
    files = for_case(project).maintenance_test_files(service.root, option)
    hashes = {name:checksum(text) for name,text in files.items()}
    if hashes != candidate.content['resource_hashes']:
        raise VersionConflict('维护合同测试资源已变化，请重新预览')
    protected = project.details.get('decision_resources', {})
    previous = {name:checksum((root/name).read_text(encoding='utf-8')) for name in files if name in protected and (root/name).is_file()}
    if any(previous.get(name) != protected[name] for name in files if name in protected):
        raise VersionConflict('既有方案测试资源已变化')
    revision_id = uid()
    released = publish(service.s, root, revision_id, previous, files, current['code_commit'],
                       message=f'发布第四轮维护合同测试资源 {revision_id}')
    versioning = Versioning(service.s)
    versioning.confirm(pid, current['baseline_id'], [], '确认第四轮维护合同', code_commit=released)
    new_contract = candidate.content['after_contract']
    project.details = {**project.details, 'maintenance_contracts': {'4': new_contract},
                       'maintenance_resource_hashes': {**protected, **hashes}}
    service.s.flush()
    updated_basis = events.basis(service, project)
    other_events = service.s.scalars(events.event_rows(service,pid).where(EngineeringDraft.id != instance.id,
        EngineeringDraft.content['successor_id'].as_string().is_(None))).all()
    successor = events.create_successor(service, instance, updated_basis)
    for previous in other_events:
        events.create_successor(service, previous, updated_basis)
    result = {'maintenance_revision_id': revision_id, 'contract_hash':new_contract['contract_hash'],
              'released_commit': released, 'successor':serialize(successor)}
    row = EngineeringDraft(id=revision_id, project_id=pid, baseline_id=successor.baseline_id, kind=APPLIED, status='READY',
        content={**candidate.content, 'preview_id': preview_id, 'request_id': request_id, 'result': result})
    service.s.add(row)
    service.s.flush()
    versioning.event(pid,'MAINTENANCE_CONTRACT_APPLIED', {'revision_id':revision_id,'released_commit':released,
                                                        'predecessor_id':instance_id,'successor_id':successor.id})
    return result, True
