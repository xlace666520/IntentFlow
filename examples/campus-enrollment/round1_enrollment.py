"""Round 1 activity and enrollment entry points."""

from copy import deepcopy

from models import activity_for, require_actor, require_integer, require_text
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
    require_actor(actor, "student")
    require_integer(at, "操作时间")
    raise NotImplementedError("第 1 轮实现本人报名与容量检查")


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
    raise NotImplementedError("第 1 轮实现本人取消报名")
