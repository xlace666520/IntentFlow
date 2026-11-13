"""执行当前业务代码的首轮受控演示；输出来自执行，不是预置验收结论。"""
import json, tempfile
from pathlib import Path
from maintenance import MaintenanceSystem
from storage import save, load

def run():
    system = MaintenanceSystem()
    trace = []
    def perform(actor, event, **kw):
        ticket = system.act(actor, event, **kw)
        trace.append({"actor": actor, "event": event, "ticket_id": ticket["id"], "status": ticket["status"]})
        return ticket
    def refused(actor, event, **kw):
        try:
            system.act(actor, event, **kw)
        except ValueError as exc:
            trace.append({"actor": actor, "event": event, "rejected": True, "reason": str(exc)})
            return
        raise AssertionError("非法操作未被拒绝")
    refused("resident-a", "submit", title="", location="1栋201")
    ticket = perform("resident-a", "submit", title="厨房漏水", location="1栋201")
    tid = ticket["id"]
    refused("resident-b", "view", ticket_id=tid)
    refused("resident-a", "close", ticket_id=tid)
    perform("dispatcher", "accept", ticket_id=tid)
    perform("dispatcher", "assign", ticket_id=tid)
    refused("worker-b", "start", ticket_id=tid)
    perform("worker-a", "start", ticket_id=tid)
    refused("worker-a", "complete", ticket_id=tid, result="")
    perform("worker-a", "complete", ticket_id=tid, result="更换阀门，漏水停止")
    perform("resident-a", "close", ticket_id=tid)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "orders.json"
        save(path, system.state)
        restored = MaintenanceSystem(load(path))
        assert restored.act("resident-a", "view", ticket_id=tid)["status"] == "closed"
        assert restored.state == system.state
    return {"source": "当前提交的业务代码受控执行", "metrics": {"core_closed": 1, "rejected_invalid": 5, "persistence_ok": 1},
            "trace": trace, "state": system.state, "limitations": ["教学身份模拟", "单次样例演示", "未验证并发与长期运行"]}

if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False))
