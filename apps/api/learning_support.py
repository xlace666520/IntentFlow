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
from intentflow_core.case_contracts import for_project, candidate_errors, STAGES
from skill_runtime import load

def install_learning_support(app,factory,data_root,root):
    router=APIRouter(prefix="/api/projects/{pid}")
    class Strict(BaseModel):
        model_config=ConfigDict(extra="forbid")
    class Citation(Strict):
        id:str
        version:str
        line_from:int=Field(ge=1,strict=True)
        line_to:int=Field(ge=1,strict=True)
        relation:Literal["SUPPORTS","CONFLICTS","LIMITS"]
        reason:str=Field(min_length=10,max_length=3000)
    class Submission(Strict):
        attempt:str=Field(min_length=1,max_length=10000)
        evidence:str=Field(default="",max_length=10000)
        reflection:str=Field(min_length=1,max_length=10000)
        checked:list[str]=Field(default_factory=list,max_length=20)
        citations:list[Citation]=Field(default_factory=list,max_length=30)
    def operation(pid,fn):
        with factory.begin() as session:
            svc=Service(session,data_root,root);svc.project(pid)
            return fn(svc)
    def stage_check(stage):
        if stage not in STAGES:raise ValueError("阶段不存在")
    @router.get('/learning/guide/{stage}')
    def lesson(pid:str,stage:str):
        stage_check(stage)
        from intentflow_core.evidence_protocol import execution_sources, normalized_lines, submission_basis
        from intentflow_core.learning_support import lesson

        def read(svc):
            artifacts = Versioning(svc.s).current_artifacts(pid)
            evidence = [item for item in artifacts if item.kind == 'Evidence']
            result = lesson(svc, pid, stage, evidence)
            counts = {item.id: len(normalized_lines(str(item.data.get('content', '')))[1])
                      for item in evidence}
            for ref in result['materials']:
                ref['lf_line_count'] = counts[ref['id']]
            return {**result, 'submission_basis': submission_basis(svc, pid),
                    'execution_sources': execution_sources(artifacts)}

        return operation(pid, read)
    @router.get('/learning/materials/{material_id}')
    def learning_material(pid: str, material_id: str, norm_policy: Literal['lf-v1'] | None = None):
        from intentflow_core.evidence_protocol import normalized_lines
        from intentflow_core.learning_support import materials

        def read(svc):
            item = next((item for item in materials(svc, pid) if item.id == material_id), None)
            if item is None:
                raise HTTPException(404, '当前项目或轮次没有这份材料')
            content = str(item.data.get('content', ''))
            lines = normalized_lines(content)[1] if norm_policy == 'lf-v1' else content.splitlines()
            return {"title": item.title, "lines": lines}

        return operation(pid, read)
    @router.get('/learning/submissions/{stage}')
    def submissions(pid:str,stage:str,round:int|None=None):
        stage_check(stage)
        from intentflow_core.learning_support import history
        return operation(pid,lambda svc:history(svc,pid,stage,round))
    @router.post('/learning/submissions/{stage}',status_code=201)
    def submit(pid:str,stage:str,body:Submission):
        stage_check(stage)
        from intentflow_core.learning_support import submit
        return operation(pid,lambda svc:submit(svc,pid,stage,{k:getattr(body,k) for k in ['attempt','evidence','reflection','checked']},[c.model_dump() for c in body.citations]))
    app.include_router(router)
