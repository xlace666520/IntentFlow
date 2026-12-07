"""Business and engineering descriptions for student-facing stage guides."""
import json
from pathlib import Path


TASKS = json.loads((Path(__file__).parent / "data/stage_business_tasks.json").read_text(encoding="utf-8"))
ROUND_FOUR_STAGES = {
    "project-context": "核对上一轮已生效的联系安排，明确本轮取消、返修、历史查询与旧工单恢复的范围。",
    "problem-evidence": "核对误报撤销、维修未解决及旧工单缺字段三类材料，记录现有流程的差距。",
    "specification": "约定谁能取消或返修、何时允许操作，以及维修历史和联系安排如何保存。",
    "engineering-intent": "",
    "software-change": "",
    "verification": "用固定提交验证取消、返修、历史记录保护及前轮方案回归。",
    "runtime-outcome": "在临时副本核对取消、返修及保存恢复结果，记录尚未观察到的业务情形。",
    "next-change": "复盘异常流转与历史恢复结果，交接尚待验证的边界。",
}


def property_tasks(number, option=None):
    rounds = TASKS["property_rounds"]
    key = {3: "3_default", 4: "4_A"}.get(number, str(number))
    base = rounds[key]
    selected = rounds.get(f"{number}_{option}", base)
    stages = dict(ROUND_FOUR_STAGES if number == 4 else base["stage_tasks"])
    if option:
        stages["project-context"] = selected["business_task"]
        for stage in ("problem-evidence", "specification", "next-change"):
            stages[stage] = f"{selected['business_task']} {stages[stage]}"
    for stage in ("engineering-intent", "software-change"):
        stages[stage] = selected["engineering_task"]
    business_task = ROUND_FOUR_STAGES["project-context"] if number == 4 and not option else selected["business_task"]
    return {"business_task": business_task, "engineering_task": selected["engineering_task"],
            "stage_tasks": stages}
