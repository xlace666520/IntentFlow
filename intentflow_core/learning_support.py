"""Server-calculated reference feedback and append-only learning submissions."""
from sqlalchemy import select
from intentflow_core.models import EngineeringDraft, serialize
from intentflow_core.case_contracts import for_project, guide, material_ref
from intentflow_core.stage_tasks import TASKS
from intentflow_core.teaching import assert_active, is_teaching_case, round_number
from intentflow_core.versioning import Versioning

def materials(service,pid):
    return [a for a in Versioning(service.s).current_artifacts(pid) if a.kind=="Evidence"]

def learning_round(project):
    if is_teaching_case(project):
        return round_number(project)
    return int(project.details.get("agile", {}).get("current_iteration", 1))

def citation_material(artifact, teaching_case):
    ref = material_ref(artifact)
    if not teaching_case and not artifact.data.get("material_version"):
        ref["version"] = "user-evidence-1"
    return ref

def lesson(service,pid,stage,available=None):
    project = service.project(pid)
    if available is None:
        available = materials(service, pid)
    if is_teaching_case(project):
        contract = for_project(project)
        from intentflow_core.case_adapter import for_case
        adapter = for_case(project)
        sample = adapter.stage_sample(contract['round'],stage,contract.get('option_id')) if contract.get('case_id') else None
        return guide(contract["round"], stage, available, contract, sample)

    generic = TASKS["generic_project_guide"]
    prompt = generic["stages"][stage]
    questions = ["我的判断", "证据与判断的对应关系", "反思与下一步"]
    sections = [
        {"id": "attempt", "title": "问题一：我的判断", "question": prompt["question"],
         "steps": [prompt["task"]], "placeholder": "写下你目前的判断与边界。"},
        {"id": "evidence", "title": "问题二：证据与判断的对应关系", "question": "哪些材料支持或限制你的判断？",
         "steps": ["指出材料、具体位置及它能说明的事实。"], "placeholder": "材料、可核对事实及它与判断的关系。"},
        {"id": "reflection", "title": "问题三：反思与下一步", "question": "你准备怎样修订或验证判断？",
         "steps": ["说明尚不明确的内容以及下一步核对方式。"], "placeholder": "待验证内容与可执行的下一步。"},
    ]
    return {"round": learning_round(project), "stage": stage, "stage_name": prompt["stage_name"],
            "task": prompt["task"], "display_task": prompt["task"], "question": prompt["question"], "inherited": [],
            "materials": [citation_material(item, False) for item in available], "questions": questions,
            "rubric_version": generic["rubric_version"], "rubric": generic["rubric"],
            "notebook": {"sections": sections,
                         "self_checks": [{**check, "id": f"{generic['rubric_version']}:{check['id']}"}
                                         for check in prompt["self_checks"]], "sample": prompt["sample"],
                         "sample_notice": "样例采用独立的校园预约情境。请使用自己项目的材料与核对结果。"}}

def history(service,pid,stage,number=None):
    current=learning_round(service.project(pid))
    n=current if number is None else number
    if not 1<=n<=current:raise ValueError("只能查看已开放轮次的学习记录")
    return [serialize(d) for d in service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,EngineeringDraft.kind=="LEARNING_SUBMISSION").order_by(EngineeringDraft.created_at)) if d.content.get("round")==n and d.content.get("stage")==stage]

def submit(service,pid,stage,answers,citations):
    project = service.project(pid)
    teaching_case = is_teaching_case(project)
    contract = None
    if teaching_case:
        assert_active(service,pid)
        contract = for_project(project)
    basis=Versioning(service.s).ensure(pid)
    info=lesson(service,pid,stage)
    refs={a.id:a for a in materials(service,pid)}
    verified=[]
    for citation in citations:
        item=refs.get(citation["id"])
        if not item:raise ValueError("引用不属于当前轮次材料")
        ref=citation_material(item, teaching_case)
        if citation["version"]!=ref["version"]:raise ValueError("引用的材料版本已变化，请重新选择")
        lines=str(item.data.get("content","")).splitlines()
        start,end=citation["line_from"],citation["line_to"]
        if not 1<=start<=end<=len(lines):raise ValueError("引用行号超出材料范围")
        verified.append({**citation,"material_hash":ref["hash"],"excerpt":"\n".join(lines[start-1:end]),"title":ref["title"]})
    judgement=answers["attempt"].strip();reflection=answers["reflection"].strip()
    focus=not contract or all(w in judgement+answers["evidence"] for w in contract["focus"])
    judgement_score=35 if len(judgement)>=40 and focus else (18 if len(judgement)>=20 else 5)
    evidence_score=35 if verified else 0
    reflection_score=30 if len(reflection)>=40 and any(w in reflection for w in ("验证","测试","限制","未","修正")) else (15 if len(reflection)>=20 else 5)
    questions=[{"id":"attempt","title":info["questions"][0],"score":judgement_score,"maximum":35,"comment":"本轮增量和判断有说明，仍需核对推理。" if judgement_score==35 else "请具体说明本轮新增任务及判断依据。"},
        {"id":"evidence","title":info["questions"][1],"score":evidence_score,"maximum":35,"comment":"引用版本与位置有效，请检查支持/冲突关系是否成立。" if verified else "请选择本轮材料，引用具体行并说明其支持、冲突或限制。"},
        {"id":"reflection","title":info["questions"][2],"score":reflection_score,"maximum":30,"comment":"已记录修正或验证方向。" if reflection_score==30 else "请补充验证方法、修改理由及尚未观察的限制。"}]
    score=sum(q["score"] for q in questions)
    if not verified:score=min(score,50)
    previous=history(service,pid,stage)
    feedback={"score":score,"maximum":100,"questions":questions,"rubric_version":info["rubric_version"],"notice":"规则参考分；引用有效性检查不等于推理正确，也不替代工程验证。",
        "next":"按反馈修订判断和证据后可再次提交。","number":len(previous)+1,"referencePoints":info["rubric"] if previous else [],
        "comparison":None}
    if previous:
        old=previous[-1]["content"]
        feedback["comparison"]={"previous_score":old["feedback"]["score"],"current_score":score,"changed_fields":[k for k in answers if answers[k]!=old["answers"].get(k)],"same_rubric":old["feedback"]["rubric_version"]==info["rubric_version"]}
    record=EngineeringDraft(project_id=pid,baseline_id=basis.baseline_id,kind="LEARNING_SUBMISSION",status="CONFIRMED",
        content={"round":info["round"],"stage":stage,"answers":answers,"citations":verified,"feedback":feedback,
                 "contract_version":contract["version"] if contract else None})
    service.s.add(record);service.s.flush()
    return serialize(record)
