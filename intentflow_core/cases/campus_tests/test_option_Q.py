import unittest
from copy import deepcopy

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, STUDENT_C, activity_state
from readmodel import organizer_promotion_view, student_status_view
from round1_enrollment import cancel_enrollment, enroll_student
from waitlist import join_waitlist


class AutomaticPromotion(unittest.TestCase):
    def test_cancellation_immediately_promotes_queue_head_and_appends_log(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
        join_waitlist(state, STUDENT_C, ACTIVITY, at=1)
        cancel_enrollment(state, STUDENT_A, ACTIVITY, at=5)
        self.assertEqual(student_status_view(state, STUDENT_B, STUDENT_B, ACTIVITY)["status"], "enrolled")
        self.assertEqual(student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)["waitlist_position"], 1)
        log = organizer_promotion_view(state, ORGANIZER, ACTIVITY)
        self.assertEqual(log, [{
            "student": STUDENT_B, "from_status": "waitlisted", "to_status": "enrolled",
            "at": 5, "trigger": "cancellation",
        }])
        cancel_enrollment(state, STUDENT_B, ACTIVITY, at=6)
        self.assertEqual(student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)["status"], "enrolled")
        self.assertEqual([row["student"] for row in organizer_promotion_view(state, ORGANIZER, ACTIVITY)], [STUDENT_B, STUDENT_C])

    def test_organizer_log_is_deep_copy_and_private(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
        cancel_enrollment(state, STUDENT_A, ACTIVITY, at=2)
        before = deepcopy(state)
        with self.assertRaises((PermissionError, ValueError)):
            organizer_promotion_view(state, STUDENT_A, ACTIVITY)
        log = organizer_promotion_view(state, ORGANIZER, ACTIVITY)
        log[0]["at"] = 100
        log.clear()
        self.assertEqual(state, before)
