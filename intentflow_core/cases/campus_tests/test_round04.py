import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, STUDENT_C, activity_state
from readmodel import organizer_summary_view, student_status_view
from round1_enrollment import cancel_enrollment, enroll_student
from storage import load_state, save_state
from waitlist import adjust_capacity, join_waitlist


class CapacityMaintenance(unittest.TestCase):
    def test_expansion_fills_multiple_seats_in_queue_order(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
        join_waitlist(state, STUDENT_C, ACTIVITY, at=2)
        adjust_capacity(state, ORGANIZER, ACTIVITY, new_capacity=3, reason="换大教室", at=3)
        b = student_status_view(state, STUDENT_B, STUDENT_B, ACTIVITY)
        c = student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)
        self.assertIn((b["status"], c["status"]), {("enrolled", "enrolled"), ("pending_confirm", "pending_confirm")})
        if b["status"] == "enrolled":
            self.assertLess(b["seat_no"], c["seat_no"])
        self.assertEqual(c["remaining_capacity"], 0)
        history = state["activities"][ACTIVITY]["capacity_history"]
        self.assertEqual(history[-1]["reason"], "换大教室")

    def test_shrink_preserves_existing_seats_and_waits_for_real_vacancy(self):
        state = activity_state(capacity=2)
        enroll_student(state, STUDENT_A, ACTIVITY)
        enroll_student(state, STUDENT_B, ACTIVITY)
        join_waitlist(state, STUDENT_C, ACTIVITY, at=1)
        adjust_capacity(state, ORGANIZER, ACTIVITY, new_capacity=1, reason="换小教室", at=2)
        self.assertEqual(organizer_summary_view(state, ORGANIZER, ACTIVITY)["enrolled"], 2)
        cancel_enrollment(state, STUDENT_A, ACTIVITY, at=3)
        waiting = student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)
        self.assertEqual((waiting["status"], waiting["remaining_capacity"]), ("waitlisted", 0))
        cancel_enrollment(state, STUDENT_B, ACTIVITY, at=4)
        promoted = student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)
        self.assertIn(promoted["status"], {"enrolled", "pending_confirm"})

    def test_invalid_capacity_changes_leave_state_intact(self):
        state = activity_state()
        before = deepcopy(state)
        for actor, capacity, reason, at in (
            (STUDENT_A, 1, "调整", 1), (ORGANIZER, True, "调整", 1), (ORGANIZER, -1, "调整", 1),
            (ORGANIZER, 2, " ", 1), (ORGANIZER, 2, "调整", False),
        ):
            with self.subTest(actor=actor, capacity=capacity, reason=reason, at=at), self.assertRaises((PermissionError, ValueError)):
                adjust_capacity(state, actor, ACTIVITY, capacity, reason, at)
            self.assertEqual(state, before)

    def test_reenrollment_preserves_prior_history(self):
        state = activity_state()
        first = enroll_student(state, STUDENT_A, ACTIVITY, at=1)
        cancel_enrollment(state, STUDENT_A, ACTIVITY, at=2)
        second = enroll_student(state, STUDENT_A, ACTIVITY, at=3)
        history = state["activities"][ACTIVITY]["enrollment_history"]
        self.assertEqual([record["status"] for record in history], ["enrolled", "cancelled", "enrolled"])
        self.assertEqual([record["at"] for record in history], [1, 2, 3])
        self.assertNotEqual(first["seat_no"], second["seat_no"])


class StorageRecovery(unittest.TestCase):
    def test_load_legacy_state_and_save_current_state(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        for field in ("waitlist", "promotion_log", "capacity_history"):
            state["activities"][ACTIVITY].pop(field, None)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "campus.json"
            path.write_text(json.dumps(state), encoding="utf-8")
            restored = load_state(path)
            activity = restored["activities"][ACTIVITY]
            self.assertEqual([activity[field] for field in ("waitlist", "promotion_log", "capacity_history")], [[], [], []])
            self.assertEqual(student_status_view(restored, STUDENT_A, STUDENT_A, ACTIVITY)["status"], "enrolled")
            save_state(restored, path)
            self.assertEqual(load_state(path), restored)

    def test_loading_invalid_json_preserves_original_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json"
            contents = b'{"activities": {\r\n'
            path.write_bytes(contents)
            with self.assertRaises(ValueError):
                load_state(path)
            self.assertEqual(path.read_bytes(), contents)
