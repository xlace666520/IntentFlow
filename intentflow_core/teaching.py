"""Server-enforced round lifecycle, evidence isolation and completion checks."""
import json
from pathlib import Path
from sqlalchemy import select, update
from intentflow_core.models import TeachingRound, Project, Artifact, SkillRun, EngineeringDraft, now, serialize
from intentflow_core.versioning import Versioning, VersionConflict
from adapters.git import git, commit, repository

TITLES = ["最小可用原型", "前向部署与用户访谈", "从数据中获取需求", "运行与维护"]

def is_teaching_case(project):
    return project.details.get("teaching_mode") is True

def round_number(project):
    return int(project.details.get("teaching_round", 1))

def visible(project, artifact):
    return not is_teaching_case(project) or (artifact.data.get("teaching_round") == round_number(project)
        and material_available(project, artifact, round_number(project))
        and (not artifact.data.get('decision_option') or artifact.data['decision_option']==project.details.get('decision_selection',{}).get('option_id'))
        and (not artifact.data.get('decision_contract_hash') or artifact.data['decision_contract_hash']==
             project.details.get('decision_contracts',{}).get(str(round_number(project)),{}).get('contract_hash')))


def material_available(project, artifact, number):
    bound = project.details.get('case_round_bindings', {}).get(str(number), {})
    if (artifact.kind == 'Evidence' and bound.get('source') == 'imported'
            and str(artifact.data.get('origin', '')).startswith('case-materials/')):
        return artifact.data.get('case_package_hash') == bound['validation_hash']
    return True

def formal_chain(objects):
    """A new upstream decision invalidates dependent results without deleting history."""
    parents = {"Context": None, "Problem": "Context", "Specification": "Problem", "EngineeringIntent": "Specification",
               "ChangeRecord": "EngineeringIntent", "Verification": "ChangeRecord", "RuntimeEvidence": "Verification",
               "EngineeringEvaluation": "RuntimeEvidence"}
    chain = {}
    for kind, parent in parents.items():
        latest = next((a for a in reversed(objects) if a.kind == kind and a.status == "CONFIRMED"), None)
        if parent and (not chain.get(parent) or not latest or chain[parent].id not in latest.sources):
            latest = None
        chain[kind] = latest
    return chain

def assert_active(service, pid):
    project = service.project(pid)
    if is_teaching_case(project):
        item = service.s.get(TeachingRound, (pid, round_number(project)))
        if not item or item.status != "ACTIVE":
            raise VersionConflict("本轮已结束；请显式开启下一轮，或按历史轮次回看")
        if item.number == 4:
            from intentflow_core.decision_release import recover
            recover(service.s, repository(project.repository), pid)

def load_materials(service, pid, number):
    from intentflow_core.case_materials import load
    load(service, pid, number)
    from intentflow_core.decisions import load_material
    load_material(service,pid,number)

def initialize(service, pid):
    for number in range(1, 5):
        service.s.add(TeachingRound(project_id=pid, number=number, status="ACTIVE" if number == 1 else "LOCKED",
                                    started_at=now() if number == 1 else ""))
    service.s.flush()
    load_materials(service, pid, 1)

def state(service, pid):
    project = service.project(pid)
    if not is_teaching_case(project):
        raise ValueError("此项目不使用新版教学轮次")
    from intentflow_core.teaching_handoff import recover
    recover(service, pid, repository(project.repository))
    items = service.s.scalars(select(TeachingRound).where(TeachingRound.project_id == pid).order_by(TeachingRound.number)).all()
    return {"current_round": round_number(project), "rounds": [{**serialize(item), "title": TITLES[item.number - 1]} for item in items],
            "completion": completion(service, pid)}

def materials(service, pid, number):
    item = service.s.get(TeachingRound, (pid, number))
    if not item or item.status == "LOCKED":
        raise VersionConflict("本轮材料尚未开放，请先结束前一轮并显式开启本轮")
    project = service.project(pid)
    return [serialize(a) for a in service.s.scalars(select(Artifact).where(Artifact.project_id == pid, Artifact.kind == "Evidence")
            .order_by(Artifact.created_at)) if a.data.get("teaching_round") == number and material_available(project, a, number)]

def completion(service, pid):
    project = service.project(pid)
    objects = Versioning(service.s).current_artifacts(pid)
    chain = formal_chain(objects)
    def latest(kind):
        return chain.get(kind) if kind in chain else next((a for a in reversed(objects) if a.kind == kind and a.status == "CONFIRMED"), None)
    ver, runtime = latest("Verification"), latest("RuntimeEvidence")
    change, evaluation = latest("ChangeRecord"), latest("EngineeringEvaluation")
    root = repository(project.repository)
    head = commit(root, "HEAD")
    clean = not git(root, "status", "--porcelain").strip()
    same = bool(ver and clean and ver.data.get("final_commit") == head)
    from intentflow_core.case_contracts import for_project
    selected = for_project(project)
    if selected.get('contract_hash'):
        same=bool(same and ver.data.get('contract_hash')==selected['contract_hash'])
    items = [
        ("Context", "项目理解已确认", bool(latest("Context"))),
        ("Problem", "问题与证据已确认", bool(latest("Problem"))),
        ("Specification", "需求经体验修订并确认", bool(latest("Specification"))),
        ("EngineeringIntent", "工程设计已确认", bool(latest("EngineeringIntent"))),
        ("ChangeRecord", "有实际修改和最终提交", bool(change and change.data.get("final_commit") and change.data.get("final_commit") != change.data.get("baseline_commit") and same)),
        ("Verification", "当前提交测试通过且工作区干净", bool(ver and ver.data.get("status") == "PASS" and same)),
        ("RuntimeEvidence", "当前提交实际运行及保存恢复", bool(runtime and ver and ver.id in runtime.sources and runtime.data.get("source") == "受控业务代码执行"
            and runtime.data.get("code_commit") == head and runtime.data.get("metrics", {}).get("persistence_ok") == 1
            and runtime.data.get("metrics", {}).get("core_closed") == 1
            and runtime.data.get('after', {}).get('persistence_scope') == 'current_round_state'
            and (not selected.get('contract_hash') or (runtime.data.get('contract_hash')==selected['contract_hash']
                 and runtime.data.get('after',{}).get('option_id')==selected['option_id'])))),
        ("EngineeringEvaluation", "评估已人工确认且目标达到", bool(evaluation and ver and runtime and ver.id in evaluation.sources and runtime.id in evaluation.sources
             and evaluation.data.get("implementation_result") == "PASS" and evaluation.data.get("field_outcome") == "PASS"
             and not (evaluation.data.get("new_problem", "").strip() and evaluation.data.get("issue_scope", "BLOCKING") == "BLOCKING"))),
    ]
    from intentflow_core.teaching_events import completion_checks
    checks = [{"id": key, "label": label, "passed": bool(passed)} for key, label, passed in items]
    checks.extend(completion_checks(service, project, head))
    return {"ready": all(check['passed'] for check in checks), "checks": checks,
            "current_commit": head, "clean": clean}

def close(service, pid, expected_round, summary):
    assert_active(service, pid)
    project = service.project(pid)
    number = round_number(project)
    if expected_round != number:
        raise VersionConflict("轮次已经变化，请刷新后重新确认")
    if len(summary.strip()) < 20:
        raise ValueError("请填写至少20字总结，说明成果、证据、限制和遗留问题")
    pending = service.s.scalar(select(SkillRun.id).where(SkillRun.project_id == pid, SkillRun.status == "GENERATING").limit(1))
    if pending:
        raise VersionConflict("候选仍在生成，暂不能结束轮次")
    checks = completion(service, pid)
    if not checks["ready"]:
        raise ValueError("不能结束：" + "、".join(c["label"] for c in checks["checks"] if not c["passed"]))
    objects = Versioning(service.s).current_artifacts(pid)
    snapshot = {"code_commit": checks["current_commit"], "baseline_id": Versioning(service.s).ensure(pid).baseline_id,
                "artifact_ids": [a.id for a in objects], "checks": checks["checks"]}
    claimed = service.s.execute(update(TeachingRound).where(TeachingRound.project_id == pid, TeachingRound.number == number,
        TeachingRound.status == "ACTIVE").values(status="COMPLETED", ended_at=now(), summary=summary.strip(), snapshot=snapshot,
        revision=TeachingRound.revision + 1).execution_options(synchronize_session=False))
    if claimed.rowcount != 1:
        raise VersionConflict("本轮已由另一操作结束")
    Versioning(service.s).event(pid, "TEACHING_ROUND_CLOSED", {"number": number, **snapshot})
    project.details = {**project.details, "teaching_round_status": "COMPLETED"}
    service.s.flush()
    service.s.expire_all()
    return state(service, pid)

def start_next(service, pid, expected_round):
    project = service.project(pid)
    from intentflow_core.teaching_handoff import recover
    recover(service, pid, repository(project.repository))
    number = round_number(project)
    current = service.s.get(TeachingRound, (pid, number))
    if number != expected_round or not current or current.status != "COMPLETED" or number >= 4:
        raise VersionConflict("请先结束当前轮；只能依次开启下一轮")
    root = repository(project.repository)
    from intentflow_core.teaching_handoff import begin, released
    if (root / '.git' / 'intentflow-round-handoff.json').exists():
        raise VersionConflict('存在未完成交接，请核对交接日志，不能覆盖已有修改')
    if git(root, "status", "--porcelain").strip() or commit(root, "HEAD") != current.snapshot["code_commit"]:
        raise VersionConflict("代码已偏离结束快照，请先恢复或核对，不能带着未知修改开启下一轮")
    claimed = service.s.execute(update(TeachingRound).where(TeachingRound.project_id == pid, TeachingRound.number == number + 1,
        TeachingRound.status == "LOCKED").values(status="ACTIVE", started_at=now(), revision=1).execution_options(synchronize_session=False))
    if claimed.rowcount != 1:
        raise VersionConflict("下一轮已被其他操作开启，请刷新")
    # Freeze inherited code, release only this round's new test contract.
    from intentflow_core.case_adapter import ADAPTER_REGISTRY, for_case
    adapter = for_case(project) or ADAPTER_REGISTRY['property-management']
    staged = adapter.round_test_source(service.root,number+1)
    target = root / "tests" / staged.name
    if target.exists():
        raise ValueError("下一轮测试文件已经存在，请检查仓库来源")
    if not staged.is_file():
        raise ValueError('本轮验收资源尚未安装，不能开启下一轮')
    import shutil
    transition = begin(service.s, root, target, commit(root, 'HEAD'))
    shutil.copy2(staged, target)
    try:
        git(root, "add", "--", "tests/" + staged.name)
        git(root, "-c", "user.name=IntentFlow Teaching", "-c", "user.email=teaching@intentflow.invalid", "commit", "-m",
            f"增加第{number+1}轮验收测试")
        base = commit(root, "HEAD")
        released(transition)
        versioning = Versioning(service.s)
        versioning.confirm(pid, versioning.ensure(pid).baseline_id, [], f"第{number+1}轮起点", code_commit=base)
        agile = {**project.details["agile"], "current_iteration": number + 1}
        project.details = {**project.details, "teaching_round": number + 1, "teaching_round_status": "ACTIVE", "agile": agile, "base_commit": base,
                           "inherited_summary": {"from_round": number, "summary": current.summary, "code_commit": current.snapshot["code_commit"]}}
        service.s.flush()
        load_materials(service, pid, number + 1)
    except Exception:
        # The transaction rollback handler restores only this exact release.
        raise
    service.s.expire_all()
    return state(service, pid)
