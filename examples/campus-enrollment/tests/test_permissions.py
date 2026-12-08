import unittest
from copy import deepcopy

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, activity_state
from round1_enrollment import cancel_enrollment, create_activity, enroll_student


class Permissions(unittest.TestCase):
    def test_cannot_create_activity_as_student(self):
        state = activity_state()
        before = deepcopy(state)
        with self.assertRaises((PermissionError, ValueError)):
            create_activity(state, STUDENT_A, "other", "另一活动", 1)
        self.assertEqual(state, before)

    def test_only_student_can_enroll(self):
        state = activity_state()
        before = deepcopy(state)
        with self.assertRaises((PermissionError, ValueError)):
            enroll_student(state, ORGANIZER, ACTIVITY)
        self.assertEqual(state, before)

    def test_cannot_cancel_someone_elses_enrollment(self):
        state = activity_state()
        enroll_student(state, STUDENT_A, ACTIVITY)
        before = deepcopy(state)
        for actor in (STUDENT_B, ORGANIZER):
            with self.subTest(actor=actor), self.assertRaises((PermissionError, ValueError)):
                cancel_enrollment(state, actor, ACTIVITY)
            self.assertEqual(state, before)
