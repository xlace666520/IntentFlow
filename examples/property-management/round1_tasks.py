"""第一轮待完成点。依据需求和测试实现，不修改受保护测试来跳过任务。"""

def create_ticket(number, owner, title, location):
    """返回 id/owner/title/location/status/assignee/result/history 字段；编号 BX-001 起。"""
    raise NotImplementedError("任务 A：建立待受理工单")

def assign_ticket(ticket, assignee):
    """在已完成权限及前置状态校验后，设置负责人并进入 assigned。"""
    raise NotImplementedError("任务 B：落实人工派单")

def finish_ticket(ticket, result):
    """在已完成角色、状态及非空校验后，保存处理结果并进入 completed。"""
    raise NotImplementedError("任务 C：保存维修结果，等待居民确认")
