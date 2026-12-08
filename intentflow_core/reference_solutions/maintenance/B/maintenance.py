"""报修流程、联系安排及取消返修；校验完成后才写入工单。"""
from copy import deepcopy
from round1_tasks import create_ticket, assign_ticket, finish_ticket

ACTORS = {"resident-a": ("resident", "林女士"), "resident-b": ("resident", "周先生"),
          "dispatcher": ("dispatcher", "陈客服"), "worker-a": ("worker", "王师傅"), "worker-b": ("worker", "赵师傅")}
STATUS = {"submitted": "待受理", "accepted": "已受理", "assigned": "已派单", "processing": "处理中",
          "completed": "待居民确认", "closed": "已关闭", "cancelled": "已取消"}

class MaintenanceSystem:
    def __init__(self, state=None):
        self.state = deepcopy(state if state is not None else {"tickets": [], "next_number": 1})

    def act(self, actor, event, ticket_id="", *, title="", location="", assignee="worker-a", at=540, result="", contact_at=None, category=None):
        history_detail = {}
        if actor not in ACTORS:
            raise ValueError("请选择有效身份")
        role = ACTORS[actor][0]
        if type(at) is not int or at < 0:
            raise ValueError("操作时间不正确")
        if event == "submit":
            if role != "resident":
                raise ValueError("只有居民可以提交报修")
            if not title.strip() or not location.strip():
                raise ValueError("请填写报修内容和位置")
            ticket = create_ticket(self.state["next_number"], actor, title, location)
            self.state["tickets"].append(ticket)
            self.state["next_number"] += 1
        else:
            ticket = next((t for t in self.state["tickets"] if t["id"] == ticket_id), None)
            if not ticket:
                raise ValueError("工单不存在")
            if ticket["history"] and at < ticket["history"][-1]["at"]:
                raise ValueError("操作时间不能倒退")
            status = ticket["status"]
            if event == "accept":
                if role != "dispatcher" or status != "submitted":
                    raise ValueError("客服只能受理待受理工单")
                ticket["status"] = "accepted"
            elif event == "assign":
                if role != "dispatcher" or status != "accepted":
                    raise ValueError("客服只能给已受理工单派单")
                if assignee not in ACTORS or ACTORS[assignee][0] != "worker":
                    raise ValueError("请选择维修人员")
                assign_ticket(ticket, assignee)
            elif event == "reschedule":
                if role != "worker" or actor != ticket["assignee"] or status not in {"assigned", "processing"}:
                    raise ValueError("只有有效工单负责人可以改约")
                old_time=ticket.get("expected_contact")
                if type(old_time) is not int or type(contact_at) is not int or not at <= contact_at <= at+1440 or not isinstance(result,str) or not result.strip():
                    raise ValueError("改约需要原安排、合法时间和非空理由")
                if not isinstance(category, str) or category not in {"resident_time_change", "parts_preparation", "urgent_dispatch"}:
                    raise ValueError("请选择有效的改约原因分类")
                entry={"actor":actor,"at":at,"old_time":old_time,"new_time":contact_at,"reason":result.strip(),"category":category}
                ticket.setdefault("contact_history",[]).append(entry)
                ticket["expected_contact"]=contact_at
            elif event == "set_contact":
                if role != "worker" or actor != ticket["assignee"]:
                    raise ValueError("只有该单负责人可以填写预计联系时间")
                if status not in {"assigned", "processing"}:
                    raise ValueError("只有已派单或处理中工单可以填写预计联系时间")
                if type(contact_at) is not int or not at <= contact_at <= at + 1440:
                    raise ValueError("预计联系时间须为操作时刻起24小时内的整数分钟")
                if ticket.get("expected_contact") is not None:
                    raise ValueError("已有联系安排，请使用改约并填写理由")
                ticket["expected_contact"] = contact_at
            elif event in {"start", "complete"}:
                if role != "worker" or actor != ticket["assignee"]:
                    raise ValueError("只有该单负责人可以处理")
                if event == "start":
                    if status != "assigned":
                        raise ValueError("只有已派单工单可以开始处理")
                    ticket["status"] = "processing"
                else:
                    if status != "processing" or not result.strip():
                        raise ValueError("处理中工单填写结果后才能提交完成")
                    finish_ticket(ticket, result)
                    history_detail["result"] = ticket["result"]
            elif event == "cancel":
                if role != "resident" or actor != ticket["owner"] or status not in {"submitted", "accepted"}:
                    raise ValueError("居民只能取消本人尚未派单的工单")
                ticket["status"] = "cancelled"
                ticket["expected_contact"] = None
            elif event == "reopen":
                if role != "resident" or actor != ticket["owner"] or status != "completed":
                    raise ValueError("居民只能对本人待确认工单申请返修")
                if not isinstance(result, str) or not result.strip():
                    raise ValueError("返修必须填写原因")
                history_detail = {"reason": result.strip(), "previous_result": ticket.get("result", "")}
                ticket["status"] = "processing"
                ticket["expected_contact"] = None
            elif event == "close":
                if actor != ticket["owner"] or status != "completed":
                    raise ValueError("居民只能确认本人待确认工单")
                ticket["status"] = "closed"
            elif event == "view":
                if role == "resident" and actor != ticket["owner"]:
                    raise ValueError("居民只能查看本人报修")
                if role == "worker" and actor != ticket["assignee"]:
                    raise ValueError("维修人员只能查看分派给自己的报修")
                return deepcopy(ticket)
            else:
                raise ValueError("本轮不支持该操作")
        ticket["history"].append({"actor": actor, "event": event, "at": at, "status": ticket["status"], **history_detail})
        return deepcopy(ticket)
