"""Round 1 activity creation, enrollment and cancellation."""

from copy import deepcopy

from models import (
    ACTIVE_STATUSES, activity_for, assign_seat, record_enrollment, remaining_capacity,
    require_actor, require_integer, require_text,
)
from waitlist import after_cancellation


def create_activity(state, actor, activity_id, title, capacity):
    organizer = require_actor(actor, "organizer")
    require_integer(capacity, "容量", minimum=1)
    activity_id = require_text(activity_id, "活动编号")
    title = require_text(title, "活动名称")
    if activity_id in state["activities"]:
        raise ValueError("活动编号已存在")
    activity = {
        "id": activity_id, "title": title, "capacity": capacity, "organizer": organizer,
        "enrollments": {}, "enrollment_history": [], "next_seat_no": 1,
        "waitlist": [], "promotion_log": [], "capacity_history": [],
    }
    state["activities"][activity_id] = activity
    return deepcopy(activity)


def enroll_student(state, actor, activity_id, at=0):
    student = require_actor(actor, "student")
    require_integer(at, "操作时间")
    activity = activity_for(state, activity_id)
    previous = activity["enrollments"].get(student, {})
    if previous.get("status") in ACTIVE_STATUSES:
        raise ValueError("已有有效报名或候补记录")
    if not remaining_capacity(activity):
        raise ValueError("活动报名已满")
    return record_enrollment(activity, student, "enrolled", at, seat_no=assign_seat(activity))


def cancel_enrollment(state, actor, activity_id, reason="", at=0):
    student = require_actor(actor, "student")
    require_integer(at, "操作时间")
    activity = activity_for(state, activity_id)
    previous_status = activity["enrollments"].get(student, {}).get("status")
    record = _cancel_student(activity, student, reason, at)
    if previous_status == "enrolled":
        after_cancellation(activity, at)
    return record


def _cancel_student(activity, student, reason, at):
    if not isinstance(reason, str):
        raise ValueError("取消原因须为文本")
    status = activity["enrollments"].get(student, {}).get("status")
    if status not in {"enrolled", "waitlisted"}:
        raise ValueError("没有可取消的本人报名或候补记录")
    if status == "waitlisted":
        activity["waitlist"].remove(student)
    return record_enrollment(activity, student, "cancelled", at, reason=reason.strip())
