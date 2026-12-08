import unittest
from copy import deepcopy

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, activity_state
from round1_enrollment import cancel_enrollment, create_activity, enroll_student


class EnrollmentInvariants(unittest.TestCase):
    def test_invalid_capacity_leaves_state_intact(self):
        state = activity_state()
        before = deepcopy(state)
        for capacity in (0, -1, True, 1.5):
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                create_activity(state, ORGANIZER, "other", "另一活动", capacity)
            self.assertEqual(state, before)

    def test_capacity_and_duplicates_leave_state_intact(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        for actor in (STUDENT_A, STUDENT_B):
            with self.subTest(actor=actor), self.assertRaises(ValueError):
                enroll_student(state, actor, ACTIVITY)
            self.assertEqual(state, before)

    def test_repeated_cancellation_is_refused_without_writes(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        cancel_enrollment(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            cancel_enrollment(state, STUDENT_A, ACTIVITY)
        self.assertEqual(state, before)

    def test_boolean_time_is_rejected_without_writes(self):
        state = activity_state()
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            enroll_student(state, STUDENT_A, ACTIVITY, at=True)
        self.assertEqual(state, before)
        enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            cancel_enrollment(state, STUDENT_A, ACTIVITY, at=False)
        self.assertEqual(state, before)

    def test_enrollment_returns_detached_record(self):
        state = activity_state()
        record = enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        record["status"] = "cancelled"
        self.assertEqual(state, before)
