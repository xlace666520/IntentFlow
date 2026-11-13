from maintenance import MaintenanceSystem

def ticket(status="submitted", assignee=""):
    return {"id":"BX-001","owner":"resident-a","title":"漏水","location":"1栋201", "status":status,
            "assignee":assignee,"result":"", "history":[]}

def system(status="submitted", assignee=""):
    return MaintenanceSystem({"tickets":[ticket(status,assignee)],"next_number":2})
