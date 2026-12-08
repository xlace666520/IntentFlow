"""Read-only enrollment views with role guards."""

from collections import Counter
from copy import deepcopy

from models import STATUSES, activity_for, remaining_capacity, require_actor


def student_status_view(state, viewer, target_student, activity_id):
    student = require_actor(viewer, "student")
    if student != require_actor(target_student, "student"):
        raise PermissionError("学生只能查看自己的报名记录")
    activity = activity_for(state, activity_id)
    record = deepcopy(activity["enrollments"].get(student, {}))
    queue = activity.get("waitlist", [])
    position = queue.index(student) + 1 if student in queue else None
    return {
        **record,
        "student": student,
        "activity_id": activity_id,
        "status": record.get("status", "not_enrolled"),
        "seat_no": record.get("seat_no"),
        "remaining_capacity": remaining_capacity(activity),
        "waitlist_position": position,
    }


def organizer_summary_view(state, actor, activity_id):
    require_actor(actor, "organizer")
    activity = activity_for(state, activity_id)
    counts = Counter(record["status"] for record in activity["enrollments"].values())
    return {
        "activity_id": activity_id,
        "title": activity["title"],
        "capacity": activity["capacity"],
        "remaining_capacity": remaining_capacity(activity),
        **{status: counts[status] for status in STATUSES},
    }


def organizer_promotion_view(state, actor, activity_id):
    require_actor(actor, "organizer")
    activity = activity_for(state, activity_id)
    return deepcopy(activity.get("promotion_log", []))
