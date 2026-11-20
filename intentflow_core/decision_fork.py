"""Copy frozen teaching provenance with local IDs and explicit original anchors."""
from copy import deepcopy
from types import SimpleNamespace
import json,hashlib
from sqlalchemy import select
from intentflow_core.models import (Artifact,ArtifactScope,Baseline,Iteration,TeachingRound,
    SkillRun,AISuggestion,EngineeringDraft,uid,serialize)
from intentflow_core.versioning import Versioning,VersionConflict

def inherit(service,source,target):
    s=service.s
    rounds=[s.get(TeachingRound,(source.id,n)) for n in (1,2)]
    bases={}
    for row in rounds:
        bid=row.snapshot.get('baseline_id')
        if not bid:raise VersionConflict('冻结成果缺少原始基线，不能伪造派生追溯')
        while bid and bid not in bases:
            b=s.get(Baseline,bid)
            if not b or b.project_id!=source.id:raise VersionConflict('冻结基线来源不完整')
            if b.members:raise VersionConflict('此快照含额外工程对象，请先使用独立导出方案；不会省略这些对象')
            bases[bid]=b;bid=b.parent_id
    iterations=list(s.scalars(select(Iteration).where(Iteration.project_id==source.id,Iteration.baseline_id.in_(bases))))
    artifacts=[a for a in s.scalars(select(Artifact).where(Artifact.project_id==source.id).order_by(Artifact.created_at)) if a.data.get('teaching_round') in (1,2)]
    runs=[r for r in s.scalars(select(SkillRun).where(SkillRun.project_id==source.id)) if
          r.inputs.get('project_context',{}).get('project',{}).get('details',{}).get('teaching_round') in (1,2)]
    drafts=[d for d in s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==source.id)) if
            d.content.get('round',d.content.get('teaching_round')) in (1,2)]
    mapping={old:uid() for old in list(bases)+[i.id for i in iterations]+[a.id for a in artifacts]+[r.id for r in runs]+[d.id for d in drafts]}
    mapping[source.id]=target.id
    def remap(value):
        if isinstance(value,str):return mapping.get(value,value)
        if isinstance(value,list):return [remap(v) for v in value]
        if isinstance(value,dict):return {mapping.get(k,k):remap(v) for k,v in value.items()}
        return value
    for b in bases.values():
        values=serialize(b);values.update(id=mapping[b.id],project_id=target.id,parent_id=mapping.get(b.parent_id,''),actor='inherited-snapshot')
        s.add(Baseline(**values))
    s.flush()
    for i in iterations:
        values=serialize(i);values.update(id=mapping[i.id],project_id=target.id,baseline_id=mapping[i.baseline_id]);s.add(Iteration(**values))
    s.flush()
    for r in runs:
        values=remap(serialize(r))
        values['inputs']={**values['inputs'],'fork_origin':{'project_id':source.id,'skill_run_id':r.id}}
        s.add(SkillRun(**values))
    s.flush()
    run_ids={r.id for r in runs}
    for item in s.scalars(select(AISuggestion).where(AISuggestion.project_id==source.id,AISuggestion.skill_run_id.in_(run_ids))):
        values=remap(serialize(item));values['id']=uid()
        local=s.get(SkillRun,mapping[item.skill_run_id])
        values['input_snapshot_hash']=hashlib.sha256(json.dumps(local.inputs,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()
        values['rationale']='继承的历史候选，非本项目新模型调用。'+values['rationale']
        s.add(AISuggestion(**values))
    for a in artifacts:
        scope=s.get(ArtifactScope,a.id)
        if not scope or scope.baseline_id not in mapping or scope.iteration_id not in mapping:
            raise VersionConflict('历史成果适用范围缺失，不能生成错误来源')
        if a.data.get('skill_run') and a.data['skill_run'] not in run_ids:
            raise VersionConflict('冻结成果引用的智能体记录缺失')
        values=remap(serialize(a));values['actor']='inherited-snapshot'
        values['data']={**values['data'],'fork_origin':{'project_id':source.id,'artifact_id':a.id,'baseline_id':scope.baseline_id}}
        copy=Artifact(**values);s.add(copy);s.flush()
        Versioning(s).record_artifact(copy,SimpleNamespace(baseline_id=mapping[scope.baseline_id],iteration_id=mapping[scope.iteration_id]))
    for d in drafts:
        if d.baseline_id in mapping:s.add(EngineeringDraft(**remap(serialize(d))))
    for n in range(1,5):
        old=rounds[n-1] if n<=2 else None
        snap=remap(deepcopy(old.snapshot)) if old else {}
        if old:snap['fork_origin']={'project_id':source.id,'baseline_id':old.snapshot['baseline_id']}
        s.add(TeachingRound(project_id=target.id,number=n,status='COMPLETED' if old else 'LOCKED',
            snapshot=snap,summary=old.summary if old else '',started_at=old.started_at if old else '',ended_at=old.ended_at if old else ''))
    state=Versioning(s).ensure(target.id)
    origin=next((i for i in iterations if i.baseline_id==rounds[1].snapshot['baseline_id']),None)
    if not origin:raise VersionConflict('第二轮工程迭代缺失')
    state.baseline_id=mapping[origin.baseline_id];state.iteration_id=mapping[origin.id];state.generation=origin.number-1
    s.flush()
    Versioning(s).event(target.id,'FROZEN_HISTORY_INHERITED',{'origin_project_id':source.id,
        'baseline_mapping':{b:mapping[b] for b in bases},'skill_mapping':{r.id:mapping[r.id] for r in runs}})
