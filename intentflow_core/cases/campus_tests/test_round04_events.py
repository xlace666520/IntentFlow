"""Fourth-round maintenance acceptance, published with the selected contract."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from models import new_state
from readmodel import student_status_view
from round1_enrollment import cancel_enrollment, create_activity, enroll_student
from storage import load_state
from waitlist import adjust_capacity, join_waitlist


OPTION = "pending"
ORGANIZER = "organizer-1"
A, B, C = "student-a", "student-b", "student-c"


class CampusMaintenanceContract(unittest.TestCase):
    def test_published_maintenance_contract(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "legacy.json"
            if OPTION == "M":
                self.check_confirmation_window(target)
            else:
                self.assertEqual(OPTION, "Q")
                self.check_promotion_sources(target)

    def check_confirmation_window(self, target):
        from waitlist import confirm_offer

        state = new_state()
        activities = ("configured", "default")
        for activity_id in activities:
            create_activity(state, ORGANIZER, activity_id, "校园活动", 1)
        state["activities"]["configured"]["confirm_window_minutes"] = 30
        for activity_id in activities:
            enroll_student(state, A, activity_id, 1)
            join_waitlist(state, B, activity_id, 2)
            cancel_enrollment(state, A, activity_id, "退选", 10)

        configured = state["activities"]["configured"]["enrollments"][B]
        default = state["activities"]["default"]["enrollments"][B]
        self.assertEqual(configured["offer_deadline"], 40)
        self.assertEqual(default["offer_deadline"], 130)

        target.write_text(json.dumps(state), encoding="utf-8")
        restored = load_state(target)
        with self.assertRaises(ValueError):
            confirm_offer(restored, B, "configured", 41)
        confirm_offer(restored, B, "configured", 40)
        confirm_offer(restored, B, "default", 130)
        for activity_id in activities:
            self.assertEqual(student_status_view(restored, B, B, activity_id)["status"], "enrolled")

    def check_promotion_sources(self, target):
        from readmodel import organizer_promotion_view

        state = new_state()
        activity_id = "campus-test"
        create_activity(state, ORGANIZER, activity_id, "校园活动", 1)
        enroll_student(state, A, activity_id, 1)
        join_waitlist(state, B, activity_id, 2)
        cancel_enrollment(state, A, activity_id, "退选", 3)
        join_waitlist(state, C, activity_id, 4)
        adjust_capacity(state, ORGANIZER, activity_id, 2, "加开名额", 5)

        log = organizer_promotion_view(state, ORGANIZER, activity_id)
        self.assertEqual([(row["student"], row["trigger"]) for row in log], [
            (B, "cancellation"),
            (C, "capacity_expansion"),
        ])
        state["activities"][activity_id]["promotion_log"][0].pop("trigger")
        original = json.dumps(state).encode("utf-8")
        target.write_bytes(original)

        restored = organizer_promotion_view(load_state(target), ORGANIZER, activity_id)
        self.assertEqual(restored, [{**log[0], "trigger": "legacy_promotion"}, log[1]])
        self.assertEqual(target.read_bytes(), original)
