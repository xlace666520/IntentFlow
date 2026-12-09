"""Property teaching API with strict round and draft-version boundaries."""
import sys, tempfile, threading
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError
from sqlalchemy import select, update
from adapters.execution import snapshot, bounded_run
from adapters.git import git, commit, repository
from intentflow_core.models import EngineeringDraft, SkillRun, Artifact, serialize
from intentflow_core.service import Service
from intentflow_core.versioning import Versioning, VersionConflict, digest
from intentflow_core.property_case import require_property, run_replay
from intentflow_core.case_adapter import for_case
from intentflow_core import teaching
from intentflow_core.prototype_review import draft, save_draft, check_session
from intentflow_core.case_contracts import for_project
from intentflow_core import prototype_contracts

def install_property_case(app, factory, data_root, root):
    router = APIRouter()
    class Strict(BaseModel):
        model_config=ConfigDict(extra="forbid")
    class Confirm(Strict):
        confirmed: Literal[True]
    class DraftInput(Strict):
        requirement_run_id: str
    class SaveDraft(DraftInput):
        output: dict
    class ActionInput(Strict):
        actor: Literal["resident-a","resident-b","dispatcher","worker-a","worker-b"]
        event: Literal["submit","accept","assign","start","complete","close","view","set_contact","cancel","reopen","reschedule","overdue"]
        ticket_id: str=""
        title: str=Field(default="",max_length=300)
        location: str=Field(default="",max_length=300)
        assignee: str="worker-a"
        at: StrictInt=Field(default=540,ge=0,le=1000000)
        contact_at: StrictInt|None=Field(default=None,ge=0,le=1000000)
        result: str=Field(default="",max_length=3000)
    class Findings(Strict):
        findings: str=Field(min_length=10,max_length=10000)
    class Decision(DraftInput):
        option: str=Field(min_length=1,max_length=300)
        reason: str=Field(min_length=10,max_length=3000)
    class DecisionRef(Strict):
        id: str
        version: str
        line_from: StrictInt=Field(ge=1)
        line_to: StrictInt=Field(ge=1)
    class DecisionPreview(Strict):
        option_id: str=Field(pattern=r'^[A-Z][A-Z0-9]{0,15}$')
        reason: str=Field(min_length=10,max_length=3000)
        evidence_refs: list[DecisionRef]=Field(min_length=1,max_length=20)
        expected_basis: dict
    class DecisionApply(Confirm):
        expected_basis: dict
        request_id: str=Field(min_length=1,max_length=100)
    class DecisionFork(Confirm):
        name: str=Field(min_length=1,max_length=200)
    class RoundInput(Confirm):
        expected_round: int=Field(ge=1,le=4)
    class CloseRound(RoundInput):
        summary: str=Field(min_length=20,max_length=10000)
    class FinalCommit(Confirm):
        final_commit: str="HEAD"
    def operation(pid, fn):
        with factory.begin() as session:
            service=Service(session,data_root,root)
            if not for_case(service.project(pid)):
                raise ValueError('此项目没有分轮教学案例')
            from intentflow_core.decisions import recover
            recover(service,pid)
            return fn(service,Versioning(session))

    def property_only(pid: str):
        with factory() as session:
            require_property(Service(session,data_root,root),pid)

    @router.get("")
    def state(pid: str, request: Request):
        def read(svc,v):
            from intentflow_core.decisions import selected_record
            number=teaching.round_number(svc.project(pid))
            basis=v.ensure(pid)
            runs=[r for r in svc.s.scalars(select(SkillRun).where(SkillRun.project_id==pid,
                    SkillRun.skill_id=="requirement-engineering",SkillRun.status=="DRAFT").order_by(SkillRun.created_at))
                  if r.inputs.get("project_context",{}).get("version_basis",{}).get("iteration_id")==basis.iteration_id
                  and r.inputs.get("project_context",{}).get("project",{}).get("details",{}).get("teaching_round")==number]
            drafts=[d for d in svc.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,
                EngineeringDraft.kind.in_(["PROPERTY_PROTOTYPE","PROPERTY_DECISION","PROPERTY_CHECK"])).order_by(EngineeringDraft.created_at))
                if d.content.get("teaching_round")==number]
            project = svc.project(pid)
            contract = for_project(project)
            adapter = for_case(project)
            workspace = adapter.workspace(contract)
            data = {"round":number,"contract":contract,"round_state":teaching.state(svc,pid),"drafts":[serialize(d) for d in drafts],
                "decision_workflow":svc.project(pid).details.get('decision_workflow',''),
                "decision_selection":svc.project(pid).details.get('decision_selection',{}),
                "decision_record":selected_record(svc,pid),
                "requirement_run_id":runs[-1].id if runs else "", "draft_hash":digest(runs[-1].suggestion) if runs else "",
                "actors":workspace['actors'], "statuses":workspace['statuses'],
                "base_commit":project.details["base_commit"],"repository_path":project.repository}
            if request.url.path.endswith('/case'):
                data['case'] = {'case_id':adapter.case_id, 'adapter_id':adapter.adapter_id,
                    'case_version':project.details.get('case_version', project.details.get('contract_version','property-contract-legacy')),
                    'workspace':workspace}
            return data
        return operation(pid,read)

    @router.get('/decisions/options')
    def decision_options(pid: str):
        from intentflow_core.decisions import options
        return operation(pid,lambda svc,v:options(svc,pid))

    @router.post('/decisions/preview',status_code=201)
    def decision_preview(pid: str,body: DecisionPreview):
        from intentflow_core.decisions import preview
        from intentflow_core.stage_tasks import property_tasks
        result = operation(pid,lambda svc,v:preview(svc,pid,body.option_id,body.reason,
            [r.model_dump() for r in body.evidence_refs],body.expected_basis))
        display = result['contract'].get('business_task') or property_tasks(3,body.option_id)['business_task']
        return {**result, "display_task":display}

    @router.post('/decisions/{preview_id}/apply',status_code=201)
    def decision_apply(pid: str,preview_id: str,body: DecisionApply):
        from intentflow_core.decisions import apply
        return operation(pid,lambda svc,v:apply(svc,pid,preview_id,body.expected_basis,body.request_id))

    @router.post('/decisions/fork',status_code=201)
    def decision_fork(pid: str,body: DecisionFork):
        from intentflow_core.decisions import fork
        return operation(pid,lambda svc,v:fork(svc,pid,body.name))

    @router.get('/decisions/validity')
    def decision_validity(pid: str):
        from intentflow_core.decisions import validity
        return operation(pid,lambda svc,v:validity(svc,pid))

    @router.post("/requirement-draft")
    def save(pid: str, body: SaveDraft):
        return operation(pid,lambda svc,v:save_draft(svc,pid,body.requirement_run_id,body.output))

    @router.post("/prototypes",status_code=201)
    def start(pid: str,body: DraftInput):
        def run(svc,v):
            current=draft(svc,pid,body.requirement_run_id)
            n=teaching.round_number(svc.project(pid))
            project=svc.project(pid)
            adapter=for_case(project)
            contract=for_project(project)
            scenario, guide = adapter.prototype_steps(n,contract)
            item=EngineeringDraft(project_id=pid,baseline_id=v.ensure(pid).baseline_id,kind="PROPERTY_PROTOTYPE",
                content={"requirement_run_id":current.id,"draft_hash":digest(current.suggestion),"teaching_round":teaching.round_number(svc.project(pid)),
                         "source":"内置需求角色模拟，非学生代码运行", "state":for_case(svc.project(pid)).prototype_initial_state(n, contract),"events":[],"findings":"",
                         "scenario_version":scenario, "steps":guide,
                         "contract_hash":contract.get('contract_hash','')})
            svc.s.add(item); svc.s.flush()
            v.event(pid,"PROPERTY_PROTOTYPE_STARTED",{"session_id":item.id,"draft_hash":item.content["draft_hash"]})
            return serialize(item)
        return operation(pid,run)

    def modify(svc,pid,sid,transform):
        item=svc.s.get(EngineeringDraft,sid)
        check_session(svc,pid,item)
        previous=item.content
        content=transform(previous)
        changed=svc.s.execute(update(EngineeringDraft).where(EngineeringDraft.id==sid,EngineeringDraft.content==previous)
            .values(content=content).execution_options(synchronize_session=False))
        if changed.rowcount!=1:
            raise VersionConflict("体验记录被另一操作更新，请刷新后重试")
        svc.s.refresh(item)
        return serialize(item)

    @router.post("/prototypes/{sid}/actions")
    def perform(pid: str,sid: str,body: dict):
        def run(svc,v):
            n=teaching.round_number(svc.project(pid))
            project = svc.project(pid)
            adapter = for_case(project)
            contract = for_project(project)
            from intentflow_core.cases.campus_prototype import Action as CampusAction
            schema = adapter.prototype_action_schema(ActionInput, CampusAction)
            try:
                payload = schema.model_validate(body).model_dump()
            except ValidationError as exc:
                raise RequestValidationError([{**error,'loc':('body',*error['loc'])} for error in exc.errors()]) from exc
            answer={}
            def transform(previous):
                if len(previous["events"])>=500:
                    raise ValueError("本次体验操作过多，请重新开始")
                result=adapter.prototype_action(previous["state"],n,contract,payload)
                answer.update(accepted=result["accepted"],reason=result["reason"])
                if result.get('detail') is not None:answer['detail']=result['detail']
                event={**payload,"accepted":result["accepted"],"reason":result["reason"],
                       "created_ticket_id":result.get("ticket",{}).get("id","") if payload['event']=="submit" else ""}
                if result["accepted"] and payload['event']=="view":
                    event["detail"]=adapter.prototype_detail(result,n,contract)
                    answer["detail"]=event["detail"]
                return {**previous,"state":result["state"],"events":previous["events"]+[event]}
            return {"session":modify(svc,pid,sid,transform),**answer}
        return operation(pid,run)

    @router.post("/prototypes/{sid}/findings")
    def findings(pid: str,sid: str,body: Findings):
        return operation(pid,lambda svc,v:modify(svc,pid,sid,lambda p:{**p,"findings":body.findings.strip()}))

    @router.post("/decisions",status_code=201)
    def decision(pid: str,body: Decision):
        def run(svc,v):
            current=draft(svc,pid,body.requirement_run_id)
            item=EngineeringDraft(project_id=pid,baseline_id=v.ensure(pid).baseline_id,kind="PROPERTY_DECISION",status="CONFIRMED",
                content={**body.model_dump(),"draft_hash":digest(current.suggestion),"teaching_round":teaching.round_number(svc.project(pid))})
            svc.s.add(item);svc.s.flush();return serialize(item)
        return operation(pid,run)

    @router.post("/baseline-check")
    def baseline(pid: str,body: Confirm):
        def run(svc,v):
            teaching.assert_active(svc,pid)
            p=svc.project(pid)
            with tempfile.TemporaryDirectory(prefix="intentflow-teaching-initial-") as tmp:
                checkout=Path(tmp)/"snapshot"
                ref=snapshot(p.repository,p.details["base_commit"],checkout,allowed_destination_root=Path(tmp))
                result=bounded_run([sys.executable,"-B","-m","unittest","discover","-s","tests","-v"],checkout,threading.Event())
            item=EngineeringDraft(project_id=pid,baseline_id=v.ensure(pid).baseline_id,kind="PROPERTY_CHECK",status="CONFIRMED",
                content={"code_commit":ref,"teaching_round":teaching.round_number(p),"source":"起始提交实际测试",**result})
            svc.s.add(item);svc.s.flush();return serialize(item)
        return operation(pid,run)

    @router.post("/replay")
    def replay(pid: str,body: Confirm):
        return operation(pid,lambda svc,v:run_replay(svc,pid))
    @router.post("/changes/{cid}/finalize")
    def finalize(pid: str,cid: str,body: FinalCommit):
        def run(svc,v):
            teaching.assert_active(svc,pid)
            change=svc.artifact(pid,cid,"ChangeRecord")
            if change.id not in {a.id for a in v.current_artifacts(pid)} or change.data.get("status") not in {"OPEN","VERIFIED"}:
                raise VersionConflict("请使用本轮变更记录")
            repo=repository(svc.project(pid).repository)
            final=commit(repo,body.final_commit)
            if git(repo,"status","--porcelain").strip() or final!=commit(repo,"HEAD"):
                raise ValueError("请先提交修改，登记当前干净工作区的最终提交")
            if final==change.data["baseline_commit"] or not git(repo,"diff","--name-only",change.data["baseline_commit"],final).strip():
                raise ValueError("尚未实现核心任务，不能将基线当作最终提交")
            git(repo,"merge-base","--is-ancestor",change.data["baseline_commit"],final)
            change.data={**change.data,"final_commit":final,"implementation_submitted":True,"status":"OPEN"}
            svc.s.flush();return serialize(change)
        return operation(pid,run)
    @router.get("/rounds")
    def rounds(pid: str):
        return operation(pid,lambda svc,v:teaching.state(svc,pid))
    @router.get("/rounds/{number}/materials")
    def materials(pid: str,number: int):
        return operation(pid,lambda svc,v:teaching.materials(svc,pid,number))
    @router.post("/rounds/close")
    def close(pid: str,body: CloseRound):
        return operation(pid,lambda svc,v:teaching.close(svc,pid,body.expected_round,body.summary))
    @router.post("/rounds/start-next")
    def next_round(pid: str,body: RoundInput):
        return operation(pid,lambda svc,v:teaching.start_next(svc,pid,body.expected_round))
    app.include_router(router, prefix="/api/projects/{pid}/property", dependencies=[Depends(property_only)])
    app.include_router(router, prefix="/api/projects/{pid}/case")
