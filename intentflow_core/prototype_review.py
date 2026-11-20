"""Bind draft exploration and findings to exact human-reviewed requirement content."""
from sqlalchemy import select
from intentflow_core.models import EngineeringDraft, SkillRun
from intentflow_core.versioning import digest, Versioning, VersionConflict
from intentflow_core.teaching import round_number, assert_active
from skill_runtime import load, validate

CORE_EVENTS = ["submit", "accept", "assign", "start", "complete", "close"]

def draft(service, pid, rid):
    assert_active(service, pid)
    run = service.s.get(SkillRun, rid)
    basis = Versioning(service.s).ensure(pid)
    if not run or run.project_id != pid or run.skill_id != "requirement-engineering" or run.status != "DRAFT":
        raise VersionConflict("请选择当前未确认需求草稿")
    if run.inputs.get("project_context", {}).get("version_basis", {}).get("iteration_id") != basis.iteration_id:
        raise VersionConflict("需求草稿属于历史版本，请重新生成")
    if run.inputs.get("project_context", {}).get("project", {}).get("details", {}).get("teaching_round") != round_number(service.project(pid)):
        raise VersionConflict("需求草稿属于其他教学轮次")
    return run

def save_draft(service, pid, rid, output):
    run = draft(service, pid, rid)
    validate(load("requirement-engineering")["output_schema"], output)
    run.suggestion = output
    service.s.flush()
    return {"requirement_run_id": rid, "draft_hash": digest(output)}

def check_session(service, pid, item):
    if not item or item.project_id != pid or item.kind != "PROPERTY_PROTOTYPE":
        raise ValueError("体验记录不存在")
    if item.content.get("teaching_round") != round_number(service.project(pid)):
        raise VersionConflict("体验属于其他轮次")
    run = draft(service, pid, item.content["requirement_run_id"])
    if item.content["draft_hash"] != digest(run.suggestion):
        raise VersionConflict("需求草稿已修改，请按新版本重新体验，历史记录保留")
    return run

def covered(events):
    owner_ticket = next((e.get("created_ticket_id") for e in events if e["event"] == "submit" and e["accepted"]), None)
    step = 0
    for e in events:
        if step < len(CORE_EVENTS) and e["accepted"] and e["event"] == CORE_EVENTS[step] and (
                step == 0 or e.get("ticket_id") == owner_ticket):
            step += 1
    return step == len(CORE_EVENTS) and any(not e["accepted"] for e in events)

def require_reviewed_prototype(service, pid, run, output):
    matching = [d for d in service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id == pid,
        EngineeringDraft.kind == "PROPERTY_PROTOTYPE")) if d.content.get("requirement_run_id") == run.id
        and d.content.get("draft_hash") == digest(output) and d.content.get("teaching_round") == round_number(service.project(pid))]
    from intentflow_core.case_contracts import for_project
    from intentflow_core.prototype_contracts import progress, steps, VERSION
    strict = for_project(service.project(pid))["strict"]
    def complete(item):
        if strict:
            current_contract=for_project(service.project(pid))
            guide=steps(round_number(service.project(pid)),current_contract.get('option_id','A'))
            return (item.content.get("scenario_version")==VERSION and
                item.content.get('contract_hash','')==current_contract.get('contract_hash','') and
                progress(item.content.get("events",[]),guide)==len(guide))
        return covered(item.content.get("events",[]))
    if not any(complete(d) and len(d.content.get("findings", "").strip()) >= 10 for d in matching):
        raise ValueError("请先保存当前需求草稿，完成同一工单核心角色体验及至少一次拒绝操作，填写发现/修订理由后再确认")
