"""Version-bound decision previews; all resource paths are server registered."""
from copy import deepcopy
import hashlib
from sqlalchemy import select, update
from adapters.git import repository, git, commit
from intentflow_core.models import EngineeringDraft, SkillRun, ProjectState
from intentflow_core.versioning import Versioning, VersionConflict, digest
from intentflow_core.teaching import assert_active, round_number
from intentflow_core.case_adapter import for_case


def require_ready(service,pid):
    p=service.project(pid)
    if p.details.get('decision_workflow')=='finite-1' and round_number(p)>=3:
        recover(service,pid)
        if not p.details.get('decision_selection'):
            raise VersionConflict('请先比较并明确应用第三轮方案，再形成需求与工程成果')


def selected_record(service,pid):
    """Read the applied revision explicitly selected by this project, never latest-any."""
    selected=service.project(pid).details.get('decision_selection') or {}
    if not isinstance(selected,dict):
        return None
    row=service.s.get(EngineeringDraft,selected['decision_revision_id']) if selected.get('decision_revision_id') else None
    if not row or row.project_id!=pid or row.kind!='DECISION_APPLIED' or not isinstance(row.content,dict) or row.content.get('option_id')!=selected.get('option_id'):
        return None
    from intentflow_core.models import Artifact
    refs=[]
    saved_refs=row.content.get('evidence_refs')
    for ref in saved_refs if isinstance(saved_refs,list) else []:
        if not isinstance(ref,dict) or not isinstance(ref.get('id'),str) or not ref['id']:
            refs.append({'title':'历史引用信息不完整','source_status':'INCOMPLETE'})
            continue
        material=service.s.get(Artifact,ref['id'])
        if material is not None and material.project_id!=pid:
            refs.append({'title':'其他项目的材料，不可显示','source_status':'FOREIGN'})
            continue
        snapshot={key:deepcopy(ref[key]) for key in ('id','version','line_from','line_to','excerpt','material_hash') if key in ref}
        refs.append({**snapshot,'title':material.title if material is not None else '原材料不可用',
                     'origin':material.data.get('origin','') if material is not None else '',
                     'source_status':'AVAILABLE' if material is not None else 'MISSING'})
    return {'id':row.id,'option_id':row.content['option_id'],'reason':row.content.get('reason',''),
            'applied_at':row.created_at,'evidence_refs':refs}


def apply(service,pid,preview_id,expected,request_id):
    """CAS serializes DB writers before the exclusive resource release."""
    from intentflow_core.decision_release import publish
    from intentflow_core.models import uid
    p=project(service,pid)
    adapter=for_case(p)
    recover(service,pid)
    previous=service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,
        EngineeringDraft.kind=='DECISION_APPLIED')).all()
    old=next((a for a in previous if a.content['request_id']==request_id),None)
    if old:
        if old.content['preview_id']!=preview_id or old.content['expected_basis']!=expected:
            raise VersionConflict('同一请求编号不能用于不同方案或依据')
        return deepcopy(old.content['result'])
    item=service.s.get(EngineeringDraft,preview_id)
    if not item or item.project_id!=pid or item.kind!='DECISION_PREVIEW':
        raise ValueError('方案预览不存在或属于其他项目')
    value=item.content
    if expected!=value['basis'] or expected!=basis(service,pid):
        raise VersionConflict('方案预览已过期，请重新比较')
    if decision_snapshot(adapter,service.root,value['option_id'])!=value['snapshot']:
        raise VersionConflict('方案资源版本已变化，请重新预览')
    root=repository(p.repository)
    if git(root,'status','--porcelain').strip() or commit(root,'HEAD')!=p.details['base_commit']:
        raise VersionConflict('已有学生修改；请保留当前项目，从第二轮冻结快照派生项目后比较其他方案')
    if service.s.scalar(select(SkillRun.id).where(SkillRun.project_id==pid,SkillRun.status=='GENERATING').limit(1)):
        raise VersionConflict('候选仍在生成，请等待后再应用方案')
    versioning=Versioning(service.s)
    # Claim the existing row without inventing an intermediate baseline. The
    # row lock lasts until commit; the final baseline binds the published HEAD.
    claim=service.s.execute(update(ProjectState).where(ProjectState.project_id==pid,
        ProjectState.baseline_id==expected['baseline_id'],ProjectState.generation==expected['generation'])
        .values(generation=ProjectState.generation).execution_options(synchronize_session=False))
    if claim.rowcount!=1:raise VersionConflict('其他操作已经改变方案依据，请重新预览')
    service.s.expire_all()
    if expected!=basis(service,pid):raise VersionConflict('取得写锁前材料或上游成果已变化，请重新预览')
    if service.s.scalar(select(SkillRun.id).where(SkillRun.project_id==pid,SkillRun.status=='GENERATING').limit(1)):
        raise VersionConflict('候选仍在生成，请等待后再应用方案')
    revision_id=uid()
    before={}
    selected=p.details.get('decision_selection',{})
    if selected:
        oldrow=service.s.get(EngineeringDraft,selected['decision_revision_id'])
        if not oldrow:raise VersionConflict('原方案来源缺失，请核对历史')
        before=oldrow.content['resource_hashes']
    new_files=adapter.decision_resource_files(service.root,value['option_id'])
    released=publish(service.s,root,revision_id,before,new_files,expected['code_commit'])
    versioning.confirm(pid,expected['baseline_id'],[],f"选择教学方案{value['option_id']}",code_commit=released)
    p.details={**p.details,'contract_version':adapter.instance_contract_version,'decision_workflow':'finite-1','decision_selection':{'option_id':value['option_id'],'decision_revision_id':revision_id,
        'contract_hash':value['contract_hash']},'decision_contracts':value['snapshot']['contracts'],
        'decision_resources':value['snapshot']['resource_hashes'],'base_commit':released}
    current=Versioning(service.s).ensure(pid)
    result={'decision_revision_id':revision_id,'baseline_id':current.baseline_id,
            'contract_hash':value['contract_hash'],'basis':basis(service,pid)}
    # Material additions are append-only and are included in the final returned basis.
    if value['option_id']!='A':
        for n in (3,):load_material(service,pid,n)
    result['basis']=basis(service,pid)
    row=EngineeringDraft(id=revision_id,project_id=pid,baseline_id=current.baseline_id,
        kind='DECISION_APPLIED',status='READY',content={'request_id':request_id,'preview_id':preview_id,
            'expected_basis':expected,'option_id':value['option_id'],'snapshot':value['snapshot'],
            'resource_hashes':value['snapshot']['resource_hashes'],'reason':value['reason'],
            'evidence_refs':value['evidence_refs'],'result':result})
    service.s.add(row);service.s.flush()
    versioning.event(pid,'DECISION_APPLIED',{'decision_revision_id':revision_id,'option_id':value['option_id'],
        'contract_hash':value['contract_hash'],'released_commit':released})
    return deepcopy(result)


def recover(service,pid):
    from intentflow_core.decision_release import recover as recover_release
    recover_release(service.s,repository(service.project(pid).repository),pid)


def load_material(service,pid,number):
    adapter=for_case(service.project(pid))
    if adapter:
        adapter.decision_material(service,pid,number)


def load_property_material(service,pid,number):
    from intentflow_core.decision_contracts import VERSION
    p=service.project(pid);selected=p.details.get('decision_selection',{});option=selected.get('option_id')
    from intentflow_core.models import Artifact
    if (number == 3 or (number == 4 and option in ('B', 'C'))) and p.details.get('decision_workflow') == 'finite-1':
        card_id='property-decision-cards-1'
        if not service.s.scalar(select(Artifact.id).where(Artifact.project_id==pid,
            Artifact.data['material_id'].as_string()==card_id, Artifact.data['teaching_round'].as_integer()==number)):
            from pathlib import Path
            import hashlib
            text=(Path(service.root)/'examples/property-management/case-materials/decisions/choice-cards.md').read_text(encoding='utf-8')
            title = '第三轮方案比较与教学需求约定' if number == 3 else '继承材料：第三轮方案比较与教学需求约定'
            service.put(pid,'Evidence',title,{'type':'Document','content':text,
                'origin':'case-materials/decisions/choice-cards.md','material_id':card_id,'material_version':'property-decisions-1',
                'source_label':'案例作者构造的需求约定','evidence_kind':'约定','teaching_round':number,
                'material_hash':hashlib.sha256(text.encode()).hexdigest(),'line_count':len(text.splitlines())})
    if option not in ('B','C'):return
    contract=p.details['decision_contracts'][str(number)]
    material_id=f"property-decision-{option}-round-{number}-{contract['contract_hash'][:12]}"
    if service.s.scalar(select(Artifact.id).where(Artifact.project_id==pid,
            Artifact.data['material_id'].as_string()==material_id)):return
    text=contract['title']+'\n\n来源：3.3新增教学情境，非真实社区观察。\n\n'
    text+=('\n'.join(contract['requirements']) if number==3 else contract['maintenance'])
    text+='\n所有时间是同一教学时间轴上的整数分钟；材料不代表代码已实现或测试通过。\n'
    import hashlib
    service.put(pid,'Evidence',f"方案{option}第{number}轮任务与规则",{'type':'Document','content':text,
        'origin':f'case-materials/decisions/{material_id}.md','material_id':material_id,'material_version':VERSION,
        'source_label':'方案专属教学约定','evidence_kind':'约定','teaching_round':number,'decision_option':option,'decision_contract_hash':contract['contract_hash'],
        'material_hash':hashlib.sha256(text.encode()).hexdigest(),'line_count':len(text.splitlines())})


def validity(service,pid):
    from intentflow_core.models import Artifact, ArtifactScope
    state=Versioning(service.s).ensure(pid)
    current={a.id for a in Versioning(service.s).current_artifacts(pid)}
    items=[]
    artifacts=list(service.s.scalars(select(Artifact).where(Artifact.project_id==pid).order_by(Artifact.created_at)))
    by_id={a.id:a for a in artifacts}
    for a in artifacts:
        if a.kind=='Evidence':continue
        scope=service.s.get(ArtifactScope,a.id)
        if a.status=='SUPERSEDED':status,reason='REPLACED','同阶段已有新的人工确认修订'
        elif a.id in current:status,reason='VALID','属于当前依据及有效来源链'
        elif a.kind in ('Context','Problem'):status,reason='RECONFIRM','方案或上游依据已变化，需阅读原内容后重新确认'
        else:status,reason='INVALID','所属迭代或上游成果已变化，不能用于当前验收'
        seen=set();queue=list(a.sources);reason_path=[]
        while queue:
            source=queue.pop(0)
            if source in seen:continue
            seen.add(source);parent=by_id.get(source)
            reason_path.append({'id':source,'current':source in current,'title':parent.title if parent else '来源缺失'})
            if parent:queue.extend(parent.sources)
        items.append({'id':a.id,'title':a.title,'kind':a.kind,'round':a.data.get('teaching_round'),
            'state':status,'reason':reason,'reason_path':reason_path,
            'sources':a.sources,'baseline_id':scope.baseline_id if scope else '',
            'action':'保持历史，只对当前依据新建确认或重新验证' if status!='VALID' else '可用于当前流程'})
    return {'baseline_id':state.baseline_id,'artifacts':items}


def fork(service,pid,name):
    """Copy the completed second-round evidence and ancestor code, never later work."""
    from intentflow_core.models import Artifact,TeachingRound,uid,serialize
    from intentflow_core import teaching
    source=service.project(pid)
    if not for_case(source):
        raise ValueError('此项目没有可派生的教学案例')
    recover(service,pid)
    second=service.s.get(TeachingRound,(pid,2))
    if round_number(source)<3 or not second or second.status!='COMPLETED' or not second.snapshot.get('code_commit'):
        raise VersionConflict('需要已结束的第二轮冻结快照才能派生方案项目')
    frozen=second.snapshot['code_commit']
    root=repository(source.repository)
    commit(root,frozen)
    target=service.data_root/'repositories'/uid()
    target.mkdir(parents=True)
    git(target,'init','-b','main')
    git(target,'fetch','--no-tags',str(root),frozen)
    git(target,'checkout','-B','main','FETCH_HEAD')
    new=service.create_project(name.strip() or source.name+'方案副本',source.description)
    new.repository=str(target);new.source_type='case'
    details=deepcopy(source.details)
    for key in ('decision_selection','decision_contracts','decision_resources','inherited_summary'):
        details.pop(key,None)
    details.update(teaching_round=2,teaching_round_status='COMPLETED',decision_workflow='finite-1',base_commit=frozen,
        fork_origin={'project_id':pid,'round':2,'code_commit':frozen,'baseline_id':second.snapshot.get('baseline_id','')})
    new.details=details
    from intentflow_core.decision_fork import inherit
    inherit(service,source,new)
    teaching.start_next(service,new.id,2)
    Versioning(service.s).event(new.id,'DECISION_FORK_CREATED',deepcopy(details['fork_origin']))
    return serialize(new)


def project(service,pid):
    p=service.project(pid)
    if not for_case(p):
        raise ValueError('此项目没有教学案例方案')
    assert_active(service,pid)
    if round_number(p)!=3:
        raise VersionConflict('方案比较只在第三轮开放')
    return p


def basis(service,pid):
    p=project(service,pid);state=Versioning(service.s).ensure(pid)
    return {'project_id':pid,'round':3,'baseline_id':state.baseline_id,'iteration_id':state.iteration_id,
            'generation':state.generation,'code_commit':commit(repository(p.repository),'HEAD'),
            'artifact_ids':[a.id for a in Versioning(service.s).current_artifacts(pid)]}


def options(service,pid):
    current=basis(service,pid)
    from intentflow_core.learning_support import materials
    from intentflow_core.case_materials import reference
    adapter=for_case(service.project(pid))
    return {'basis':current,'options':deepcopy(list(adapter.decision_options(service.root).values())),
            'materials':[reference(a) for a in materials(service,pid)],
            'selected':service.project(pid).details.get('decision_selection',{})}


def preview(service,pid,option,reason,refs,expected):
    if expected!=basis(service,pid):
        raise VersionConflict('方案依据已变化，请刷新后重新比较')
    adapter=for_case(service.project(pid))
    if option not in adapter.decision_options(service.root) or len(reason.strip())<10 or not refs:
        raise ValueError('请选择已登记方案并说明理由及材料依据')
    from intentflow_core.learning_support import materials
    available={a.id:a for a in materials(service,pid)}
    checked=[]
    for ref in refs:
        a=available.get(ref['id'])
        from intentflow_core.case_materials import reference
        actual=reference(a) if a else None
        if not actual or ref['version']!=actual['version']:
            raise ValueError('方案引用不属于当前材料或版本不匹配')
        lines=a.data['content'].splitlines();start,end=ref['line_from'],ref['line_to']
        if not 1<=start<=end<=len(lines):raise ValueError('方案引用行号无效')
        checked.append({**ref,'excerpt':'\n'.join(lines[start-1:end]),'material_hash':actual['hash']})
    p=service.project(pid)
    if git(p.repository,'status','--porcelain').strip():
        raise VersionConflict('案例存在未提交修改，请先保存并核对')
    spec=decision_snapshot(adapter,service.root,option)
    value={'basis':expected,'option_id':option,'reason':reason.strip(),'evidence_refs':checked,
           'snapshot':spec,'contract':spec['contracts']['3'],'contract_hash':spec['hash'],
           'affected':['需求草稿与角色体验','工程范围与实质修改','专属测试与业务运行','第四轮维护'],
           'files':list(spec['resource_hashes']),'source':'方案比较预览，尚未应用'}
    item=EngineeringDraft(project_id=pid,baseline_id=expected['baseline_id'],kind='DECISION_PREVIEW',content=value)
    service.s.add(item);service.s.flush()
    return {'preview_id':item.id,**deepcopy(value)}


def decision_snapshot(adapter, root, option):
    contracts = {str(number):adapter.compile_decision_contract(option,number) for number in (3,4)}
    hashes = {name:hashlib.sha256(text.encode()).hexdigest()
              for name,text in adapter.decision_resource_files(root,option).items()}
    return {'option_id':option,'contracts':contracts,'resource_hashes':hashes,
            'hash':digest({'contracts':contracts,'resources':hashes})}
