import unittest
from copy import deepcopy

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, STUDENT_C, activity_state
from readmodel import student_status_view
from round1_enrollment import cancel_enrollment, enroll_student
from waitlist import join_waitlist


class Waitlist(unittest.TestCase):
    def test_queue_entries_report_one_based_rank_without_formal_seat(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
        join_waitlist(state, STUDENT_C, ACTIVITY, at=1)
        for rank, student in enumerate((STUDENT_B, STUDENT_C), start=1):
            view = student_status_view(state, student, student, ACTIVITY)
            self.assertEqual(view["status"], "waitlisted")
            self.assertEqual(view["waitlist_position"], rank)
            self.assertIsNone(view["seat_no"])
            self.assertEqual(view["remaining_capacity"], 0)

    def test_invalid_joins_leave_activity_untouched(self):
        state = activity_state()
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            join_waitlist(state, STUDENT_B, ACTIVITY, at=0)
        self.assertEqual(state, before)
        enroll_student(state, STUDENT_A, ACTIVITY)
        join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
        before = deepcopy(state)
        for actor, at in ((STUDENT_A, 2), (STUDENT_B, 2), (STUDENT_C, True), (STUDENT_C, -1), (ORGANIZER, 2)):
            with self.subTest(actor=actor, at=at), self.assertRaises((PermissionError, ValueError)):
                join_waitlist(state, actor, ACTIVITY, at=at)
            self.assertEqual(state, before)

    def test_cancelling_waitlist_entry_does_not_promote_another_student(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
        join_waitlist(state, STUDENT_C, ACTIVITY, at=2)
        cancel_enrollment(state, STUDENT_B, ACTIVITY, at=3)
        view = student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)
        self.assertEqual((view["status"], view["waitlist_position"]), ("waitlisted", 1))
