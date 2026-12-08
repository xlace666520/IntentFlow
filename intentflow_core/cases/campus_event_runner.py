"""Replay a campus maintenance scenario against the isolated fixed checkout."""

from copy import deepcopy
import json
from pathlib import Path
import random
import sys


ORGANIZER = "organizer-1"
A, B, C = "student-a", "student-b", "student-c"
ACTIVITY = "campus-event"
LEGACY_ACTIVITY = "campus-legacy"


def _configured_window(case, state, title, at, revised):
    from readmodel import student_status_view
    from round1_enrollment import cancel_enrollment, create_activity, enroll_student
    from storage import load_state, save_state
    from waitlist import confirm_offer, join_waitlist

    create_activity(state, ORGANIZER, LEGACY_ACTIVITY, title, 1)
    enroll_student(state, A, LEGACY_ACTIVITY, at - 30)
    join_waitlist(state, B, LEGACY_ACTIVITY, at - 20)
    cancel_enrollment(state, A, LEGACY_ACTIVITY, "退选", at - 10)
    snapshot_path = case / "event-legacy.json"
    save_state(state, snapshot_path)
    restored = load_state(snapshot_path)
    legacy_match = restored == state
    old_activity = restored["activities"][LEGACY_ACTIVITY]
    old_activity["confirm_window_minutes"] = 30
    legacy_offer = old_activity["enrollments"][B].copy()

    def accepts_through_deadline(activity_id, deadline):
        try:
            confirm_offer(restored, B, activity_id, deadline + 1)
        except ValueError:
            pass
        else:
            return False
        try:
            confirm_offer(restored, B, activity_id, deadline)
        except ValueError:
            return False
        return student_status_view(restored, B, B, activity_id)["status"] == "enrolled"

    create_activity(restored, ORGANIZER, ACTIVITY, title, 1)
    restored["activities"][ACTIVITY]["confirm_window_minutes"] = 30
    enroll_student(restored, A, ACTIVITY, at - 2)
    join_waitlist(restored, B, ACTIVITY, at - 1)
    cancel_enrollment(restored, A, ACTIVITY, "退选", at)
    deadline = at + (30 if revised else 120)
    offer = restored["activities"][ACTIVITY]["enrollments"][B].copy()
    confirmed = accepts_through_deadline(ACTIVITY, deadline)
    legacy_deadline = at - 10 + 120
    legacy_confirmed = accepts_through_deadline(LEGACY_ACTIVITY, legacy_deadline)

    checks = {
        "chk_campus_m_configured_window_applies_to_new_offers": (
            offer.get("status") == "pending_confirm"
            and offer.get("offer_at") == at
            and offer.get("offer_deadline") == deadline
        ),
        "chk_campus_m_default_and_legacy_deadlines_preserved": (
            legacy_match and legacy_offer.get("status") == "pending_confirm"
            and legacy_offer.get("offer_at") == at - 10
            and legacy_offer.get("offer_deadline") == legacy_deadline
            and legacy_confirmed
        ),
        "chk_campus_m_confirmation_at_configured_deadline": confirmed,
    }
    return restored, checks, {"restored_from_snapshot": legacy_match}


def _shrink_cancellation(case, state, title, at, _revised):
    from readmodel import student_status_view
    from round1_enrollment import cancel_enrollment, create_activity, enroll_student
    from storage import load_state, save_state
    from waitlist import adjust_capacity, join_waitlist

    create_activity(state, ORGANIZER, ACTIVITY, title, 2)
    enroll_student(state, A, ACTIVITY, at - 4)
    enroll_student(state, B, ACTIVITY, at - 3)
    join_waitlist(state, C, ACTIVITY, at - 2)

    def status(student):
        return student_status_view(state, student, student, ACTIVITY)

    adjust_capacity(state, ORGANIZER, ACTIVITY, 1, "场地缩容", at - 1)
    kept_enrollments = (
        status(A)["status"] == status(B)["status"] == "enrolled"
        and status(C)["remaining_capacity"] == 0
    )
    cancel_enrollment(state, A, ACTIVITY, "第一次退选", at)
    waiting = status(C)
    still_full = (
        status(B)["status"] == "enrolled"
        and waiting["status"] == "waitlisted"
        and waiting["remaining_capacity"] == 0
    )
    cancel_enrollment(state, B, ACTIVITY, "第二次退选", at + 1)
    pending = status(C)
    snapshot_path = case / "event-state.json"
    save_state(state, snapshot_path)
    restored = load_state(snapshot_path)
    checks = {
        "chk_campus_m_shrink_keeps_existing_enrollments": kept_enrollments,
        "chk_campus_m_cancellation_at_capacity_blocks_offer": still_full,
        "chk_campus_m_offer_resumes_below_capacity": (
            pending["status"] == "pending_confirm"
            and pending["remaining_capacity"] == 0
            and restored == state
        ),
    }
    return state, checks, {"restored_from_snapshot": restored == state}


def _promotion_triggers(case, state, title, at, revised):
    from readmodel import organizer_promotion_view
    from round1_enrollment import cancel_enrollment, create_activity, enroll_student
    from storage import load_state
    from waitlist import adjust_capacity, join_waitlist

    create_activity(state, ORGANIZER, ACTIVITY, title, 1)
    enroll_student(state, A, ACTIVITY, at - 20)
    join_waitlist(state, B, ACTIVITY, at - 15)
    cancel_enrollment(state, A, ACTIVITY, "退选", at - 10)
    join_waitlist(state, C, ACTIVITY, at - 5)
    adjust_capacity(state, ORGANIZER, ACTIVITY, 2, "开放额外名额", at)
    activity = state["activities"][ACTIVITY]
    log = organizer_promotion_view(state, ORGANIZER, ACTIVITY)
    triggers = [
        (B, "cancellation", at - 10),
        (C, "capacity_expansion" if revised else "cancellation", at),
    ]
    log_matches = [(row.get("student"), row.get("trigger"), row.get("at")) for row in log] == triggers
    unchanged = deepcopy(state)
    if log:
        log[0]["trigger"] = "invalid"
    try:
        organizer_promotion_view(state, A, ACTIVITY)
    except (ValueError, PermissionError):
        read_only = bool(log) and state == unchanged
    else:
        read_only = False

    old_state = deepcopy(state)
    old_log = old_state["activities"][ACTIVITY]["promotion_log"]
    if old_log:
        old_log[0].pop("trigger", None)
    target = case / "event-legacy.json"
    raw = json.dumps(old_state, sort_keys=True).encode("utf-8")
    target.write_bytes(raw)
    restored = load_state(target)
    old_view = organizer_promotion_view(restored, ORGANIZER, ACTIVITY)
    legacy_trigger = "legacy_promotion" if revised else None
    legacy_compatible = (
        len(old_view) == 2
        and old_view[0].get("trigger") == legacy_trigger
        and old_view[0].get("student") == B
        and old_view[0].get("at") == at - 10
        and old_view[1:] == activity["promotion_log"][1:]
    )
    preserved = target.read_bytes() == raw
    checks = {
        "chk_campus_q_promotion_sources_are_distinct": log_matches,
        "chk_campus_q_legacy_trigger_is_compatible": legacy_compatible and preserved,
        "chk_campus_q_promotion_view_is_read_only": read_only,
    }
    return state, checks, {"legacy_records_preserved": legacy_compatible, "legacy_file_preserved": preserved}


def _rejoin_order(case, state, title, at, _revised):
    from readmodel import student_status_view
    from round1_enrollment import cancel_enrollment, create_activity, enroll_student
    from storage import load_state, save_state
    from waitlist import adjust_capacity, join_waitlist

    create_activity(state, ORGANIZER, ACTIVITY, title, 1)
    enroll_student(state, A, ACTIVITY, at - 65)
    join_waitlist(state, B, ACTIVITY, at - 60)
    adjust_capacity(state, ORGANIZER, ACTIVITY, 2, "扩容递补", at - 50)
    join_waitlist(state, C, ACTIVITY, at - 40)
    adjust_capacity(state, ORGANIZER, ACTIVITY, 1, "场地缩容", at - 20)
    cancel_enrollment(state, B, ACTIVITY, "退选后重新候补", at - 10)
    join_waitlist(state, B, ACTIVITY, at)
    activity = state["activities"][ACTIVITY]
    current_time = activity["enrollments"][B]["at"]
    queue_times = [
        row["at"] for row in activity["enrollment_history"]
        if row["student"] == B and row["status"] == "waitlisted"
    ]
    first_position = student_status_view(state, C, C, ACTIVITY)["waitlist_position"]
    second_position = student_status_view(state, B, B, ACTIVITY)["waitlist_position"]
    snapshot_path = case / "event-state.json"
    save_state(state, snapshot_path)
    restored = load_state(snapshot_path)
    stable = restored == state
    cancel_enrollment(restored, A, ACTIVITY, "释放正式名额", at + 5)
    checks = {
        "chk_campus_q_rejoin_records_current_queue_time": current_time == at and queue_times == [at - 60, at],
        "chk_campus_q_rejoin_keeps_earlier_waiter_first": (first_position, second_position) == (1, 2),
        "chk_campus_q_next_vacancy_promotes_earlier_waiter": (
            stable and student_status_view(restored, C, C, ACTIVITY)["status"] == "enrolled"
            and student_status_view(restored, B, B, ACTIVITY)["status"] == "waitlisted"
        ),
    }
    return restored, checks, {"restored_from_snapshot": stable}


FIXTURES = {
    "campus_m_configurable_confirm_window": _configured_window,
    "campus_m_shrink_cancellation": _shrink_cancellation,
    "campus_q_promotion_triggers": _promotion_triggers,
    "campus_q_rejoin_order": _rejoin_order,
}


def simulate(case, specification):
    sys.path.insert(0, str(case))
    from models import new_state

    fixture = FIXTURES[specification["fixture_id"]]
    number = random.Random(specification["seed"]).randrange(100, 1000)
    state, checks, restore = fixture(
        case, new_state(), f"校园活动 {number}", specification["logical_time"],
        bool(specification.get("maintenance_revision")),
    )
    return {"state": state, "checks": checks, "restore_result": restore, "corrupt_file_preserved": None}


if __name__ == "__main__":
    case_dir = Path(sys.argv[1]).resolve()
    specification = json.loads(sys.argv[2])
    print(json.dumps(simulate(case_dir, specification), sort_keys=True, allow_nan=False))
