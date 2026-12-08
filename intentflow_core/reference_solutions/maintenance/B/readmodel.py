"""居民详情：只读展示负责人、维修结果及有效状态下的联系安排。"""
from maintenance import ACTORS, STATUS

def resident_detail(ticket, actor):
    if actor not in ACTORS or ACTORS[actor][0] != "resident" or actor != ticket["owner"]:
        raise ValueError("居民只能查看本人报修")
    assignee = ACTORS.get(ticket.get("assignee"))
    assignee_name = assignee[1] if assignee and assignee[0] == "worker" else "待分派"
    return {
        "contact_history": [{"category":"legacy_unclassified", **entry} for entry in ticket.get("contact_history",[])],
        "number": ticket["id"],
        "title": ticket["title"],
        "status": STATUS[ticket["status"]],
        "assignee_name": assignee_name,
        "result": ticket.get("result") or "",
        "contact_time": ticket.get("expected_contact") if ticket["status"] in {"assigned", "processing"} else None,
    }
