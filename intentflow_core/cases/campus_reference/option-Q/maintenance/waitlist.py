"""FIFO waitlist with automatic enrollment and append-only promotion history."""

from models import (
    ACTIVE_STATUSES, activity_for, assign_seat, record_enrollment, remaining_capacity,
    require_actor, require_integer, require_text,
)


def join_waitlist(state, actor, activity_id, at):
    student = require_actor(actor, "student")
    require_integer(at, "操作时间")
    activity = activity_for(state, activity_id)
    if activity["enrollments"].get(student, {}).get("status") in ACTIVE_STATUSES:
        raise ValueError("已有有效报名或候补记录")
    if remaining_capacity(activity):
        raise ValueError("活动仍有名额，可以直接报名")
    activity.setdefault("waitlist", []).append(student)
    return record_enrollment(activity, student, "waitlisted", at)


def _promote_available_seats(activity, at, trigger="cancellation"):
    queue = activity.get("waitlist", [])
    promoted = []
    while queue and remaining_capacity(activity):
        student = queue.pop(0)
        promoted.append(record_enrollment(activity, student, "enrolled", at, seat_no=assign_seat(activity)))
        activity.setdefault("promotion_log", []).append({
            "student": student, "from_status": "waitlisted", "to_status": "enrolled",
            "at": at, "trigger": trigger,
        })
    return promoted


def after_cancellation(activity, at):
    _promote_available_seats(activity, at)


def auto_promote(state, actor, activity_id, at):
    require_actor(actor, "organizer")
    require_integer(at, "操作时间")
    return _promote_available_seats(activity_for(state, activity_id), at)


def adjust_capacity(state, actor, activity_id, new_capacity, reason, at):
    organizer = require_actor(actor, "organizer")
    require_integer(new_capacity, "新容量")
    require_integer(at, "操作时间")
    reason = require_text(reason, "调整原因")
    activity = activity_for(state, activity_id)
    old_capacity = activity["capacity"]
    change = {
        "actor": organizer, "old_capacity": old_capacity, "new_capacity": new_capacity,
        "reason": reason, "at": at,
    }
    activity["capacity"] = new_capacity
    activity.setdefault("capacity_history", []).append(change.copy())
    if new_capacity > old_capacity:
        _promote_available_seats(activity, at, trigger="capacity_expansion")
    return change
