"""第二轮居民详情：只读展示已有负责人和维修结果。"""
from maintenance import ACTORS, STATUS

def resident_detail(ticket, actor):
    if actor not in ACTORS or ACTORS[actor][0] != "resident" or actor != ticket["owner"]:
        raise ValueError("居民只能查看本人报修")
    assignee = ACTORS.get(ticket.get("assignee"))
    assignee_name = assignee[1] if assignee and assignee[0] == "worker" else "待分派"
    return {
        "number": ticket["id"],
        "title": ticket["title"],
        "status": STATUS[ticket["status"]],
        "assignee_name": assignee_name,
        "result": ticket.get("result") or "",
    }
