"""FIFO waitlist with a reserved offer that each student confirms."""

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


def _offer_available_seats(activity, at):
    queue = activity.get("waitlist", [])
    minutes = activity.get("confirm_window_minutes", 120)
    if type(minutes) is not int or minutes < 1:
        minutes = 120
    while queue and remaining_capacity(activity):
        student = queue.pop(0)
        record_enrollment(activity, student, "pending_confirm", at, offer_at=at, offer_deadline=at + minutes)


def after_cancellation(activity, at):
    _offer_available_seats(activity, at)


def _pending_offer(activity, student, at):
    record = activity["enrollments"].get(student, {})
    if record.get("status") != "pending_confirm":
        raise ValueError("本人没有待确认的递补资格")
    if at < record["offer_at"]:
        raise ValueError("操作时间早于递补发出时间")
    return record


def confirm_offer(state, actor, activity_id, at):
    student = require_actor(actor, "student")
    require_integer(at, "操作时间")
    activity = activity_for(state, activity_id)
    offer = _pending_offer(activity, student, at)
    if at > offer["offer_deadline"]:
        raise ValueError("递补资格已超过确认期限")
    return record_enrollment(activity, student, "enrolled", at, seat_no=assign_seat(activity))


def decline_offer(state, actor, activity_id, reason, at):
    student = require_actor(actor, "student")
    require_integer(at, "操作时间")
    reason = require_text(reason, "放弃原因")
    activity = activity_for(state, activity_id)
    _pending_offer(activity, student, at)
    record = record_enrollment(activity, student, "declined", at, reason=reason)
    _offer_available_seats(activity, at)
    return record


def expire_offers(state, actor, activity_id, at):
    require_actor(actor, "organizer")
    require_integer(at, "操作时间")
    activity = activity_for(state, activity_id)
    expired_students = [
        student for student, record in activity["enrollments"].items()
        if record["status"] == "pending_confirm" and record["offer_deadline"] < at
    ]
    expired = [
        record_enrollment(activity, student, "declined", at, reason="确认超时")
        for student in expired_students
    ]
    if expired:
        _offer_available_seats(activity, at)
    return expired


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
        _offer_available_seats(activity, at)
    return change
