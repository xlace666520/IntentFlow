"""Role registry and shared state operations for the campus case."""

from copy import deepcopy


ACTORS = {
    "student-a": {"id": "student-a", "name": "周同学", "role": "student"},
    "student-b": {"id": "student-b", "name": "吴同学", "role": "student"},
    "student-c": {"id": "student-c", "name": "郑同学", "role": "student"},
    "organizer-1": {"id": "organizer-1", "name": "团委李老师", "role": "organizer"},
}
STATUSES = ("enrolled", "waitlisted", "pending_confirm", "cancelled", "declined")
ACTIVE_STATUSES = frozenset({"enrolled", "waitlisted", "pending_confirm"})
OCCUPIED_STATUSES = frozenset({"enrolled", "pending_confirm"})


def new_state():
    return {"activities": {}}


def require_actor(actor, role):
    actor_id = actor.get("id") if isinstance(actor, dict) else actor
    if not isinstance(actor_id, str) or ACTORS.get(actor_id, {}).get("role") != role:
        raise PermissionError(f"需要 {role} 身份")
    return actor_id


def require_integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label}须为不小于 {minimum} 的整数")


def require_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}不能为空")
    return value.strip()


def activity_for(state, activity_id):
    if not isinstance(activity_id, str) or activity_id not in state["activities"]:
        raise ValueError("活动不存在")
    return state["activities"][activity_id]


def remaining_capacity(activity):
    occupied = sum(record["status"] in OCCUPIED_STATUSES for record in activity["enrollments"].values())
    return max(0, activity["capacity"] - occupied)


def assign_seat(activity):
    seat_no = activity["next_seat_no"]
    activity["next_seat_no"] += 1
    return seat_no


def record_enrollment(activity, student, status, at, **details):
    record = {
        "student": student, "activity_id": activity["id"], "status": status,
        "seat_no": None, "at": at, **details,
    }
    activity["enrollments"][student] = record
    activity["enrollment_history"].append(deepcopy(record))
    return deepcopy(record)
