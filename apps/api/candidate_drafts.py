"""Teaching contracts, editable candidate drafts and versioned learning feedback."""
import json
import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from sqlalchemy import select, update
from intentflow_core.models import EngineeringDraft, SkillRun, serialize
from intentflow_core.service import Service, _normalize_output
from intentflow_core.versioning import Versioning, VersionConflict
from intentflow_core.teaching import assert_active
from intentflow_core.case_contracts import for_project, candidate_errors
from skill_runtime import load

def install_candidate_drafts(app,factory,data_root,root):
    router=APIRouter(prefix="/api/projects/{pid}")
    class Strict(BaseModel):
        model_config=ConfigDict(extra="forbid")
    class DraftBody(Strict):
        revision:int=Field(ge=0)
        fields:dict[str,str]
        checks:list[bool]=Field(default_factory=list,max_length=20)
        referenceValues:dict[str,str]=Field(default_factory=dict)
    def operation(pid,fn):
        with factory.begin() as session:
            svc=Service(session,data_root,root);svc.project(pid)
            return fn(svc)
    def current_run(svc,pid,rid):
        run=svc.s.get(SkillRun,rid);p=svc.project(pid);basis=Versioning(svc.s).ensure(pid)
        if not run or run.project_id!=pid:raise ValueError("草稿不存在")
        if run.status not in {"DRAFT","ERROR"}:raise VersionConflict("此候选已处理，不能覆盖")
        pc=run.inputs.get("project_context",{})
        if pc.get('project',{}).get('details',{}).get('contract_version','property-contract-legacy')!=p.details.get('contract_version','property-contract-legacy'):
            raise VersionConflict('草稿对应的轮次合同已升级，请保留原稿并重新分析')
        if pc.get("version_basis",{}).get("iteration_id")!=basis.iteration_id or pc.get("project",{}).get("details",{}).get("teaching_round")!=p.details.get("teaching_round"):
            raise VersionConflict("草稿属于旧轮次或旧基线，请重新分析")
        return run
    @router.get('/runs/{rid}/draft')
    def read_draft(pid:str,rid:str):
        def read(svc):
            run=current_run(svc,pid,rid)
            item=next((d for d in svc.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,EngineeringDraft.kind=="CANDIDATE_DRAFT")) if d.content.get("run_id")==rid),None)
            return item.content if item else {"run_id":rid,"revision":0,"fields":None,"checks":[],"referenceValues":{},"validation_errors":[]}
        return operation(pid,read)
    @router.put('/runs/{rid}/draft')
    def save_draft(pid:str,rid:str,body:DraftBody):
        def save(svc):
            assert_active(svc,pid);run=current_run(svc,pid,rid)
            if len(json.dumps([body.fields,body.referenceValues],ensure_ascii=False))>400000:raise ValueError("草稿内容过长")
            schema=load(run.skill_id)["output_schema"];output={};errors=[]
            for key,spec in schema["properties"].items():
                value=body.fields.get(key,"")
                if spec.get('type')=='array' and spec.get('items',{}).get('type')=='array':
                    output[key]=[]
                    for index,line in enumerate(value.splitlines(),1):
                        if not line.strip():continue
                        try:
                            args=json.loads(line)
                            if not isinstance(args,list) or not args or any(not isinstance(arg,str) for arg in args):raise ValueError()
                            output[key].append(args)
                        except ValueError:errors.append({"field":key,"message":f"第 {index} 行：请填写非空 JSON 字符串参数数组。"})
                else:output[key]=[line for line in value.splitlines() if line.strip()] if spec.get('type')=='array' else value.strip()
            output=_normalize_output(run.skill_id,output)
            from jsonschema import Draft202012Validator
            errors += [{"field":".".join(map(str,e.path)),"message":e.message} for e in Draft202012Validator(schema).iter_errors(output)]
            if not errors:errors=candidate_errors(run.skill_id,output,for_project(svc.project(pid)))
            item=next((d for d in svc.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,EngineeringDraft.kind=="CANDIDATE_DRAFT")) if d.content.get("run_id")==rid),None)
            value={"run_id":rid,"round":for_project(svc.project(pid))["round"],"revision":body.revision+1,"fields":body.fields,"checks":body.checks,"referenceValues":{k:v for k,v in body.referenceValues.items() if k in schema['properties']},"validation_errors":errors}
            if item:
                if item.content["revision"]!=body.revision:raise VersionConflict("草稿已被另一页面修改，请复制内容后重新打开合并")
                old=item.content
                result=svc.s.execute(update(EngineeringDraft).where(EngineeringDraft.id==item.id,EngineeringDraft.content==old).values(content=value).execution_options(synchronize_session=False))
                if result.rowcount!=1:raise VersionConflict("草稿保存冲突")
            else:
                if body.revision!=0:raise VersionConflict("草稿版本不存在")
                svc.s.add(EngineeringDraft(id=str(uuid.uuid5(uuid.NAMESPACE_URL,f"candidate/{pid}/{rid}")),project_id=pid,baseline_id=Versioning(svc.s).ensure(pid).baseline_id,kind="CANDIDATE_DRAFT",content=value))
            if run.status=="ERROR":run.status="DRAFT"
            svc.s.flush();return value
        return operation(pid,save)
    app.include_router(router)
