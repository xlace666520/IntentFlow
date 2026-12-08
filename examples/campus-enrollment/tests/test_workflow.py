import unittest

from fixtures import ACTIVITY, STUDENT_A, STUDENT_B, activity_state
from round1_enrollment import cancel_enrollment, enroll_student


class EnrollmentWorkflow(unittest.TestCase):
    def test_student_cancellation_releases_a_formal_seat(self):
        state = activity_state()
        first = enroll_student(state, STUDENT_A, ACTIVITY, at=1)
        self.assertEqual(first["status"], "enrolled")
        self.assertGreater(first["seat_no"], 0)
        cancelled = cancel_enrollment(state, STUDENT_A, ACTIVITY, "有课", at=2)
        self.assertEqual(cancelled["status"], "cancelled")
        second = enroll_student(state, STUDENT_B, ACTIVITY, at=3)
        self.assertEqual(second["status"], "enrolled")
        self.assertGreater(second["seat_no"], 0)
