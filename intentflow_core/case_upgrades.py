"""Preview and apply static material editions only on a teaching copy."""
from copy import deepcopy

from sqlalchemy import select

from adapters.git import commit, git, repository
from intentflow_core.case_adapter import for_case
from intentflow_core.case_materials import catalog_from, load_bound_materials
from intentflow_core.case_packages import CasePackageStore, binding, builtin_binding
from intentflow_core.models import EngineeringDraft, EngineeringEvent, SkillRun, TeachingRound
from intentflow_core.teaching import round_number
from intentflow_core.versioning import VersionConflict, Versioning, digest


def scope(service, pid):
    project = service.project(pid)
    adapter = for_case(project)
    if not adapter or not project.details.get('fork_origin',{}).get('project_id'):
        raise VersionConflict('请在案例派生副本上预览和应用资源升级')
    rounds = list(service.s.scalars(select(TeachingRound).where(TeachingRound.project_id==pid).order_by(TeachingRound.number)))
    if not any(row.status != 'COMPLETED' for row in rounds):
        raise VersionConflict('所有轮次均已冻结')
    return project, adapter, rounds


def basis(service, project, rounds):
    version = Versioning(service.s).ensure(project.id)
    return {'baseline_id':version.baseline_id,'iteration_id':version.iteration_id,'generation':version.generation,
            'head':commit(project.repository,'HEAD'),'round_statuses':{str(row.number):row.status for row in rounds},
            'binding_hash':digest(project.details.get('case_round_bindings',{}))}


def proposed(service, adapter, case_version):
    package, directory = CasePackageStore(service.data_root).find(adapter.case_id, case_version)
    rows = list(catalog_from(directory/'case-materials', package.manifest['resource_hashes']))
    if {row['round'] for row in rows} != {1, 2, 3, 4}:
        raise ValueError('用于升级的案例包须提供四轮完整材料目录')
    return binding(package, 'imported')


def preview(service, pid, case_version):
    project, adapter, rounds = scope(service, pid)
    before = project.details.get('case_round_bindings') or {
        str(row.number):builtin_binding(service.root, adapter.case_id) for row in rounds}
    target = proposed(service, adapter, case_version)
    frozen = [row.number for row in rounds if row.status == 'COMPLETED']
    changed = [row.number for row in rounds if row.status != 'COMPLETED'
               and before[str(row.number)]['validation_hash'] != target['validation_hash']]
    if not changed:
        raise VersionConflict('未冻结轮次已经绑定所选案例版本')
    old = {name: checksum for number in changed for name, checksum in before[str(number)]['resource_hashes'].items()}
    new = target['resource_hashes']
    value = {'basis':basis(service,project,rounds),'before':before,'after':target,
             'frozen_rounds':frozen,'updated_rounds':changed,
             'resources':{ 'added':sorted(set(new)-set(old)), 'removed':sorted(set(old)-set(new)),
                 'changed':sorted(name for name in old.keys() & new.keys() if old[name]!=new[name])}}
    row = EngineeringDraft(project_id=pid,baseline_id=value['basis']['baseline_id'],kind='CASE_UPGRADE_PREVIEW',
                           status='PREVIEW',content=value)
    service.s.add(row)
    service.s.flush()
    return {'preview_id':row.id,**deepcopy(value)}


def apply(service, pid, preview_id, expected, request_id):
    request_hash = digest({'preview_id':preview_id,'basis':expected})
    previous = service.s.scalar(select(EngineeringEvent).where(EngineeringEvent.project_id==pid,
        EngineeringEvent.kind=='CASE_UPGRADE_APPLIED',EngineeringEvent.details['request_id'].as_string()==request_id))
    if previous:
        if previous.details['request_hash'] != request_hash:
            raise VersionConflict('案例升级请求已经使用不同依据')
        return previous.details['result']
    project, adapter, rounds = scope(service, pid)
    row = service.s.get(EngineeringDraft,preview_id)
    if not row or row.project_id != pid or row.kind != 'CASE_UPGRADE_PREVIEW':
        raise ValueError('本项目没有该案例升级预览')
    value = row.content
    if expected != value['basis'] or expected != basis(service,project,rounds):
        raise VersionConflict('项目依据已变化，请重新预览')
    repo = repository(project.repository)
    if git(repo,'status','--porcelain').strip():
        raise VersionConflict('请先保存和登记学生工作区的改动')
    if service.s.scalar(select(SkillRun.id).where(SkillRun.project_id==pid, SkillRun.status=='GENERATING').limit(1)):
        raise VersionConflict('候选仍在生成，请等待结束后升级')
    target = proposed(service, adapter, value['after']['case_version'])
    if target != value['after']:
        raise VersionConflict('预览的案例资源已变化')
    bindings = {**value['before'], **{str(number):target for number in value['updated_rounds']}}
    project.details = {**project.details,'case_id':adapter.case_id,'adapter_id':adapter.adapter_id,
                       'case_version':target['case_version'],'case_round_bindings':bindings}
    current = round_number(project)
    version = Versioning(service.s)
    if current in value['updated_rounds']:
        version.confirm(pid,expected['baseline_id'],[],'升级案例静态材料',code_commit=expected['head'])
        load_bound_materials(service,pid,current,target)
    result = {'preview_id':preview_id,'case_version':target['case_version'],
              'updated_rounds':value['updated_rounds'],'frozen_rounds':value['frozen_rounds']}
    version.event(pid,'CASE_UPGRADE_APPLIED',{'request_id':request_id,'request_hash':request_hash,'result':result})
    return result
