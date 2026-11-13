"""第一轮最小居民详情；后续轮次根据反馈逐步扩充。"""
from maintenance import ACTORS, STATUS

def resident_detail(ticket, actor):
    if actor not in ACTORS or ACTORS[actor][0] != "resident" or actor != ticket["owner"]:
        raise ValueError("居民只能查看本人报修")
    return {"number": ticket["id"], "title": ticket["title"], "status": STATUS[ticket["status"]]}
