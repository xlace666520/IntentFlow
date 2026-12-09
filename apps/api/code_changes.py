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

def install_code_changes(app,factory,data_root,root):
    router=APIRouter()
    class Strict(BaseModel):
        model_config=ConfigDict(extra="forbid")
    class Upgrade(Strict):
        confirmed:Literal[True]
    class CodePreview(Strict):
        mode:Literal['reference','model','manual']
        files:dict[str,str]=Field(default_factory=dict)
    def operation(pid,fn):
        with factory.begin() as session:
            svc=Service(session,data_root,root);svc.project(pid)
            return fn(svc)
    @router.get('/code/files')
    def code_files(pid:str):
        from intentflow_core.code_changes import files
        return operation(pid,lambda svc:files(svc,pid))
    @router.get('/code/records')
    def code_records(pid:str):
        def read(svc):
            number=for_project(svc.project(pid))['round']
            return [serialize(d) for d in svc.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,EngineeringDraft.kind.in_(['CODE_PREVIEW','CODE_GENERATION'])).order_by(EngineeringDraft.created_at)) if d.content.get('round')==number]
        return operation(pid,read)
    @router.post('/code/preview',status_code=201)
    def code_preview(pid:str,body:CodePreview):
        from intentflow_core.code_changes import preview, CodeGenerationError
        try:return operation(pid,lambda svc:preview(svc,pid,body.mode,body.files))
        except CodeGenerationError as exc:
            def record(svc):
                item=EngineeringDraft(project_id=pid,baseline_id=Versioning(svc.s).ensure(pid).baseline_id,kind='CODE_GENERATION',status='ERROR',content={'round':for_project(svc.project(pid))['round'],'generation_attempts':exc.attempts,'error':str(exc)})
                svc.s.add(item);svc.s.flush();return item.id
            identifier=operation(pid,record)
            raise HTTPException(400,detail=str(exc)+' 记录编号：'+identifier) from exc
    @router.post('/code/{did}/apply')
    def code_apply(pid:str,did:str,body:Upgrade):
        from intentflow_core.code_changes import apply
        return operation(pid,lambda svc:apply(svc,pid,did))
    from fastapi import Depends
    from intentflow_core.property_teaching import require_property
    def property_only(pid: str):
        with factory() as session:
            require_property(Service(session,data_root,root),pid)
    app.include_router(router,prefix='/api/projects/{pid}/property',dependencies=[Depends(property_only)])
    app.include_router(router,prefix='/api/projects/{pid}/case')
