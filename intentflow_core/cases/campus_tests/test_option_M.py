import unittest
from copy import deepcopy

from fixtures import ACTIVITY, ORGANIZER, STUDENT_A, STUDENT_B, STUDENT_C, activity_state
from readmodel import student_status_view
from round1_enrollment import cancel_enrollment, enroll_student
from waitlist import confirm_offer, decline_offer, expire_offers, join_waitlist


def pending_offer(second_student=False):
    state = activity_state()
    enroll_student(state, STUDENT_A, ACTIVITY)
    join_waitlist(state, STUDENT_B, ACTIVITY, at=1)
    if second_student:
        join_waitlist(state, STUDENT_C, ACTIVITY, at=2)
    cancel_enrollment(state, STUDENT_A, ACTIVITY, at=10)
    return state


class ManualPromotion(unittest.TestCase):
    def test_offer_reserves_seat_and_can_be_confirmed_at_deadline(self):
        state = pending_offer()
        view = student_status_view(state, STUDENT_B, STUDENT_B, ACTIVITY)
        self.assertEqual(view["status"], "pending_confirm")
        self.assertEqual(view["remaining_capacity"], 0)
        self.assertIsNone(view["seat_no"])
        self.assertEqual(view["offer_at"], 10)
        self.assertEqual(view["offer_deadline"], 130)
        before = deepcopy(state)
        for denied in (
            lambda: enroll_student(state, STUDENT_C, ACTIVITY, at=11),
            lambda: confirm_offer(state, STUDENT_C, ACTIVITY, at=11),
            lambda: confirm_offer(state, STUDENT_B, ACTIVITY, at=131),
            lambda: join_waitlist(state, STUDENT_B, ACTIVITY, at=11),
        ):
            with self.assertRaises((PermissionError, ValueError)):
                denied()
            self.assertEqual(state, before)
        expire_offers(state, ORGANIZER, ACTIVITY, at=130)
        self.assertEqual(state, before)
        self.assertEqual(confirm_offer(state, STUDENT_B, ACTIVITY, at=130)["status"], "enrolled")

    def test_declining_offer_reserves_seat_for_next_student(self):
        state = pending_offer(second_student=True)
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            decline_offer(state, STUDENT_B, ACTIVITY, reason=" ", at=20)
        self.assertEqual(state, before)
        self.assertEqual(decline_offer(state, STUDENT_B, ACTIVITY, reason="有课", at=20)["status"], "declined")
        view = student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)
        self.assertEqual((view["status"], view["offer_deadline"]), ("pending_confirm", 140))

    def test_only_organizer_can_expire_and_expiry_passes_seat_to_next_student(self):
        state = pending_offer(second_student=True)
        before = deepcopy(state)
        with self.assertRaises((PermissionError, ValueError)):
            expire_offers(state, STUDENT_B, ACTIVITY, at=131)
        self.assertEqual(state, before)
        expire_offers(state, ORGANIZER, ACTIVITY, at=131)
        self.assertEqual(student_status_view(state, STUDENT_B, STUDENT_B, ACTIVITY)["status"], "declined")
        self.assertEqual(student_status_view(state, STUDENT_C, STUDENT_C, ACTIVITY)["status"], "pending_confirm")
