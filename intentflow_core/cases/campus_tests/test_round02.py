import unittest
from copy import deepcopy

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, activity_state
from readmodel import organizer_summary_view, student_status_view
from round1_enrollment import enroll_student


class EnrollmentViews(unittest.TestCase):
    def test_unregistered_student_sees_remaining_capacity_without_seat(self):
        state = activity_state(capacity=2)
        before = deepcopy(state)
        view = student_status_view(state, STUDENT_A, STUDENT_A, ACTIVITY)
        self.assertEqual(view["status"], "not_enrolled")
        self.assertIsNone(view["seat_no"])
        self.assertIsNone(view["waitlist_position"])
        self.assertEqual(view["remaining_capacity"], 2)
        self.assertEqual(state, before)

    def test_only_student_can_view_own_details(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        for actor in (STUDENT_B, ORGANIZER):
            with self.subTest(actor=actor), self.assertRaises((PermissionError, ValueError)):
                student_status_view(state, actor, STUDENT_A, ACTIVITY)
            self.assertEqual(state, before)

    def test_enrolled_student_view_returns_actual_seat_and_is_detached(self):
        state = activity_state()
        record = enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        view = student_status_view(state, STUDENT_A, STUDENT_A, ACTIVITY)
        self.assertEqual(view["status"], "enrolled")
        self.assertEqual(view["seat_no"], record["seat_no"])
        self.assertEqual(view["remaining_capacity"], 0)
        view["status"] = "cancelled"
        self.assertEqual(state, before)

    def test_organizer_summary_has_aggregate_counts_and_rejects_student(self):
        state = activity_state(capacity=2)
        enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        summary = organizer_summary_view(state, ORGANIZER, ACTIVITY)
        self.assertEqual(summary["capacity"], 2)
        self.assertEqual(summary["enrolled"], 1)
        self.assertEqual(summary["remaining_capacity"], 1)
        with self.assertRaises((PermissionError, ValueError)):
            organizer_summary_view(state, STUDENT_A, ACTIVITY)
        self.assertEqual(state, before)
