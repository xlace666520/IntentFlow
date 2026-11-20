"""Server-calculated reference feedback and append-only learning submissions."""
from sqlalchemy import select
from intentflow_core.models import Artifact, EngineeringDraft, serialize
from intentflow_core.case_contracts import for_project, guide, material_ref
from intentflow_core.versioning import Versioning

def materials(service,pid):
    return [a for a in Versioning(service.s).current_artifacts(pid) if a.kind=="Evidence"]

def lesson(service,pid,stage):
    contract=for_project(service.project(pid))
    return guide(contract["round"],stage,materials(service,pid),contract)

def history(service,pid,stage,number=None):
    current=for_project(service.project(pid))["round"]
    n=current if number is None else number
    if not 1<=n<=current:raise ValueError("只能查看已开放轮次的学习记录")
    return [serialize(d) for d in service.s.scalars(select(EngineeringDraft).where(EngineeringDraft.project_id==pid,EngineeringDraft.kind=="LEARNING_SUBMISSION").order_by(EngineeringDraft.created_at)) if d.content.get("round")==n and d.content.get("stage")==stage]

def submit(service,pid,stage,answers,citations):
    from intentflow_core.teaching import assert_active
    assert_active(service,pid)
    basis=Versioning(service.s).ensure(pid)
    info=lesson(service,pid,stage)
    refs={a.id:a for a in materials(service,pid)}
    verified=[]
    for citation in citations:
        item=refs.get(citation["id"])
        if not item:raise ValueError("引用不属于当前轮次材料")
        ref=material_ref(item)
        if citation["version"]!=ref["version"]:raise ValueError("引用的材料版本已变化，请重新选择")
        lines=str(item.data.get("content","")).splitlines()
        start,end=citation["line_from"],citation["line_to"]
        if not 1<=start<=end<=len(lines):raise ValueError("引用行号超出材料范围")
        verified.append({**citation,"material_hash":ref["hash"],"excerpt":"\n".join(lines[start-1:end]),"title":ref["title"]})
    contract=for_project(service.project(pid))
    judgement=answers["attempt"].strip();reflection=answers["reflection"].strip()
    focus=all(w in judgement+answers["evidence"] for w in contract["focus"])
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
        content={"round":contract["round"],"stage":stage,"answers":answers,"citations":verified,"feedback":feedback,"contract_version":contract["version"]})
    service.s.add(record);service.s.flush()
    return serialize(record)
