"""第一轮核心实现；权限、前置状态和操作历史由维护流程统一处理。"""

def create_ticket(number, owner, title, location):
    """返回 id/owner/title/location/status/assignee/result/history 字段；编号 BX-001 起。"""
    return {
        "id": f"BX-{number:03d}",
        "owner": owner,
        "title": title.strip(),
        "location": location.strip(),
        "status": "submitted",
        "assignee": "",
        "result": "",
        "history": [],
    }

def assign_ticket(ticket, assignee):
    """在已完成权限及前置状态校验后，设置负责人并进入 assigned。"""
    ticket["assignee"] = assignee
    ticket["status"] = "assigned"

def finish_ticket(ticket, result):
    """在已完成角色、状态及非空校验后，保存处理结果并进入 completed。"""
    ticket["result"] = result.strip()
    ticket["status"] = "completed"
