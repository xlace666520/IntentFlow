"""Property teaching starter and reviewable outlines, separate from execution evidence."""
from pathlib import Path
import json, shutil, sys, tempfile, threading
from adapters.execution import snapshot, bounded_run
from adapters.git import git, commit, repository
from intentflow_core.models import uid, serialize
from intentflow_core.teaching import initialize, assert_active, round_number, TITLES
PROPERTY_ITERATION_GOALS = ["建立报修核心闭环", "依据试用反馈展示负责人和结果", "依据模拟工单完善联系安排", "取消返修及旧数据维护"]
def refresh_legacy_reference_drafts(session_factory):
    return 0


def require_property(service, pid):
    p = service.project(pid)
    if p.details.get("example_kind") != "property-management" or not p.details.get("teaching_mode"):
        raise ValueError("此操作只适用于新版独立物业教学项目")
    return p


def create_property(service, name, description="", ai=None, agile=None, resource_binding=None):
    from intentflow_core.case_packages import builtin_binding
    bound = resource_binding or builtin_binding(service.root, 'property-management')
    p = service.create_project(name or "青禾社区物业实践", description or "先完成物业报修核心闭环，再按四轮逐步改进。",
        ai=ai, iteration_count=4, iteration_length_weeks=(agile or {}).get("length_weeks", 2), iteration_goals=PROPERTY_ITERATION_GOALS)
    source = service.root / "examples/property-management"
    target = service.data_root / "repositories" / uid()
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("case-materials", "events", "independent-tasks", "manifest.json", "__pycache__", "*.pyc", ".git"))
    git(target, "init", "-b", "main"); git(target, "add", ".")
    git(target, "-c", "user.name=IntentFlow", "-c", "user.email=local@intentflow.invalid", "commit", "-m",
        "增加第一轮核心报修脚手架")
    p.repository = str(target); p.source_type = "case"
    p.details = {**p.details, "example_kind": "property-management", "teaching_mode": True, "teaching_round": 1, "teaching_round_status": "ACTIVE",
        **{key:bound[key] for key in ('case_id', 'case_version', 'adapter_id')},
        "case_round_bindings": {str(number):bound for number in range(1,5)},
        "scenario_version": "property-scenario-1", "contract_version":"property-contract-3", "decision_workflow":"finite-1", "dataset_name": "intentflow-property", "instance_id": "qinghe-core-mvp",
        "base_commit": commit(target, "HEAD"), "problem_statement": "口头报修交接不连续，需要可查询和可确认的核心流程",
        "agile": {**p.details["agile"], "progress_semantics": "persisted_teaching_rounds"}}
    service.s.flush(); initialize(service, p.id)
    return p


def evidence_excerpts(sources):
    """Quote the selected input snapshots, without inventing observations."""
    result = []
    for source in sources:
        if source.get('kind') not in {'Evidence', 'RuntimeEvidence'}:
            continue
        data = source.get('data', {})
        lines = str(data.get('content', '')).splitlines()
        body = [(n, line.strip()) for n, line in enumerate(lines, 1)
                if line.strip() and not line.lstrip().startswith(('#', '所属：'))
                and line.strip() not in {'[', ']', '{', '}', '},'}]
        if not body:
            continue
        number, text = body[0]
        excerpt = text[:400]
        version = data.get('material_version', 'unversioned')
        nature = data.get('evidence_kind', '运行记录' if source['kind'] == 'RuntimeEvidence' else '人工提供，待核对')
        origin = data.get('origin') or data.get('source_label') or '本次所选输入'
        result.append(f"《{source['title']}》（版本：{version}；ID：{source['id']}；"
                      f"位置：{origin} 第{number}行；性质：{nature}）原文摘录：“{excerpt}”"
                      + ('（本行未全文展示）' if len(text) > len(excerpt) else ''))
    return result


def reference_draft(skill_id, service, pid, sources=None):
    """Editable outlines, never user/LLM/run evidence."""
    n = round_number(require_property(service, pid))
    cmd = lambda name: ["{python}", "-m", "unittest", "discover", "-s", "tests", "-p", name]
    title, problem, goal, allowed = {
        1: ("建立物业报修核心闭环", "口头登记和交接缺少统一可追踪记录", "居民提交到确认同一张工单", ["round1_tasks.py", "learner_tests/**"]),
        2: ("依据试用反馈呈现负责人和结果", "教学反馈反映详情缺少负责人和结果，需在继承版本核对", "本人读取已保存负责人和结果", ["readmodel.py", "learner_tests/**"]),
        3: ("根据本轮数据确定联系安排需求", "模拟样本指出联系信息缺口，需检查口径和当前实现", "负责人填写合法安排，本人在有效状态查看", ["maintenance.py", "readmodel.py", "learner_tests/**"]),
        4: ("维护取消返修与旧数据兼容", "业务变更需要明确取消返修的权限状态和保护", "仅合法角色状态允许取消返修", ["maintenance.py", "readmodel.py", "storage.py", "learner_tests/**"]),
    }[n]
    from intentflow_core.case_contracts import for_project
    current_contract = for_project(service.project(pid))
    if current_contract["strict"]:
        title, problem, goal, allowed = (current_contract[k] for k in ("title","problem","goal","allowed_scope"))
    requirements = {
        1:["居民提交必填内容和位置后获得唯一编号", "客服受理并人工指派维修人员", "仅负责人开始并填写结果后提交完成", "仅本人确认待确认工单"],
        2:["本人详情返回assignee_name与result", "未分派或未完成时不虚构已有信息", "查询不改变工单"],
        3:["仅负责人在已派单或处理中填写操作后24小时内预计联系时间", "本人详情contact_time仅在已派单或处理中返回", "历史缺字段及终态返回None"],
        4:["本人派单前可以取消", "本人待确认时填写原因返修，保留负责人并清理过期安排", "旧工单可查，终态不保留联系承诺"],
    }[n]
    if n>=3 and current_contract.get('option_id'):
        requirements=current_contract['requirements']+( [current_contract['maintenance']] if n==4 else [])
    protected = [p for p in ["maintenance.py", "readmodel.py", "storage.py", "round1_tasks.py"] if p not in allowed]
    protected += ["tests/**", "run_demo.py", "README.md", ".gitignore"]
    result = {
        "project-understanding": {"stakeholders": ["居民", "客服", "维修人员"], "system_boundary": goal,
            "core_modules": ["maintenance.py权限状态", "round1_tasks.py核心任务", "readmodel.py详情", "storage.py保存"],
            "business_objects": ["居民", "工单", "负责人", "结果"], "repository_structure": ["maintenance.py", "round1_tasks.py", "readmodel.py", "tests/", "run_demo.py"],
            "workflow": "提交→受理→派单→处理→结果→确认", "constraints": ["教学身份模拟", "本地单机保存", TITLES[n-1]],
            "unknown_questions": ["真实使用效果需现场观察", "请补充当前材料未能回答的问题"]},
        "evidence-analysis": {"title": title, "problem_statement": problem,
            "supporting_evidence": evidence_excerpts(sources or []),
            "affected_area": goal, "unknown_questions": ["模拟样本不代表真实社区", "代码行为需执行确认"],
            "rationale": "区分材料事实、原因假设和实际运行。", "observation": problem, "affected_users": "居民、客服、维修人员",
            "current_state": problem, "expected_state": goal, "sufficiency": "用于教学需求讨论；未运行不代表复现或通过", "impact": "交接和信息理解受影响"},
        "requirement-engineering": {"title": title, "user_need": goal, "functional_requirements": requirements,
            "quality_requirements": ["本人访问", "非法操作拒绝", "保存结果一致"], "business_rules": requirements,
            "constraints": ["不接入短信收费或自动承诺", "不以模拟结果推断真实收益"],
            "success_criteria": ["本轮验收与已释放回归实际通过", "固定提交的业务演示成功", "保存恢复经检查"], "why_change": problem, "decision": "GO"},
        "intent-design": {"title": title+"工程设计", "goal": goal, "allowed_scope": allowed, "protected_scope": protected,
            "protected_behavior": ["非法身份和越权拒绝", "已确认核心流程"], "invariants": ["输入与状态限制", "保存恢复一致"],
            "acceptance": requirements, "acceptance_criteria": ["本轮场景及以前已释放行为均满足"],
            "preservation_tests": [cmd("test_permissions.py")], "invariant_tests": [cmd("test_invariants.py")],
            "acceptance_tests": [cmd("test_*.py")], "open_questions": ["真实业务效果未观察"],
            "rationale": "修改范围与任务一致，保护已确认接口和测试，不弱化断言。",
            "field_target": ["core_closed == 1", "persistence_ok == 1", "round_contract_ok == 1"]},
        "outcome-evaluation": {"title": f"第{n}轮运行评估", "effect_gap": "依据实际执行记录填写，未观察用户效果明确列出。",
            "new_problem": "", "issue_scope":"BACKLOG", "recommended_action": "OBSERVE", "rationale": "受控运行仅支持约定任务；真实试用和长期效果另需证据。"},
    }.get(skill_id, {})
    if skill_id == "intent-design":
        from intentflow_core.case_contracts import for_project
        contract = for_project(service.project(pid))
        if contract["strict"]:
            for key in ("allowed_scope","protected_scope","preservation_tests","invariant_tests","acceptance_tests","field_target"):
                result[key] = contract[key]
    return result


def change_preview(service, pid):
    require_property(service, pid)
    raise ValueError("新版不提供一键答案；请按工程设计完成并提交核心任务")


def apply_fix(service, pid):
    return change_preview(service, pid)


def run_replay(service, pid):
    p = service.project(pid); assert_active(service, pid)
    from intentflow_core.versioning import Versioning
    objects = Versioning(service.s).current_artifacts(pid)
    ver = next((a for a in reversed(objects) if a.kind == "Verification" and a.data.get("status") == "PASS" and a.status == "CONFIRMED"), None)
    if not ver:
        raise ValueError("请先通过本轮实际代码验证")
    root = repository(p.repository); ref = ver.data["final_commit"]
    if git(root, "status", "--porcelain").strip() or commit(root, "HEAD") != ref:
        raise ValueError("当前代码与通过验证的提交不一致，请提交并重新验证")
    with tempfile.TemporaryDirectory(prefix="intentflow-teaching-run-") as tmp:
        checkout = Path(tmp) / "snapshot"
        snapshot(root, ref, checkout, allowed_destination_root=Path(tmp))
        from intentflow_core.case_adapter import for_case
        from intentflow_core.case_contracts import for_project
        active_contract=for_project(p)
        result = for_case(p).run_round_verification_fixture(checkout, round_number(p), active_contract)
        if result["execution_status"] != "FINISHED" or result["exit_code"] != 0:
            raise ValueError("实际业务运行失败：" + result["output"][-3000:])
        try:
            output = json.loads(result["output"])
        except (ValueError, TypeError) as exc:
            raise ValueError("运行输出不是可解析记录") from exc
        if output.get('round') != round_number(p) or output.get('persistence_scope') != 'current_round_state' or not output.get('round_checks', {}).get('round_state_roundtrip'):
            raise ValueError('缺少本轮业务state的保存恢复证据')
        if active_contract.get('option_id') and (output.get('option_id')!=active_contract['option_id'] or not output.get('round_checks',{}).get('decision_branch')):
            raise ValueError('缺少已选方案的实际运行证据')
        from intentflow_core.teaching_verification import execution_contract
        change=service.artifact(pid,ver.sources[0],'ChangeRecord')
        intent=service.artifact(pid,change.sources[0],'EngineeringIntent')
        selected=execution_contract(intent.data,root,ref)
        groups=[]
        for level,field in (('L2','preservation_tests'),('L3','invariant_tests'),('L4','acceptance_tests')):
            for command in selected[field]:
                argv=[sys.executable if value=='{python}' else value for value in command]
                checked=bounded_run(argv,checkout,threading.Event(),timeout=60)
                if checked['execution_status']!='FINISHED' or checked['exit_code']!=0 or 'Ran 0 tests' in checked['output'] or 'no tests ran' in checked['output'].lower():
                    raise ValueError('当前登记回归未通过，不能记录运行成功：'+checked['output'][-2000:])
                groups.append({'level':level,'command':command,**checked})
        checks={'status':'PASS','groups':groups,'learning_tests':selected['learning_tests']}
        metrics = {**output.get("metrics", {}), "round_contract_ok": 1}
        if metrics.get("core_closed") != 1 or metrics.get("persistence_ok") != 1:
            raise ValueError("核心闭环或保存恢复未完成")
    return serialize(service.put(pid, "RuntimeEvidence", f"第{round_number(p)}轮实际提交运行记录", {
        "content": "固定提交临时副本执行跨角色业务、拒绝及保存恢复；不代表生产部署或真实收益。",
        "metrics": metrics, "after": output, "execution": result, "contract_execution": checks,
        "source": "受控业务代码执行", "code_commit": ref,"contract_hash":active_contract.get('contract_hash','')}, [ver.id], actor="controlled-runner", workflow_step="runtime-outcome"))
