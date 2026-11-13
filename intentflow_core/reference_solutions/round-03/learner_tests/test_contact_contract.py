"""Additional third-round boundaries, rejection atomicity and persistence."""
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from maintenance import MaintenanceSystem, STATUS
from readmodel import resident_detail
from storage import load, save


def assigned_system():
    system = MaintenanceSystem()
    ticket = system.act("resident-a", "submit", title="漏水", location="201")
    system.act("dispatcher", "accept", ticket["id"])
    system.act("dispatcher", "assign", ticket["id"])
    return system, ticket["id"]


class ContactContract(unittest.TestCase):
    def test_time_window_boundaries_in_both_writable_states(self):
        for status in ("assigned", "processing"):
            for contact in (540, 1980):
                with self.subTest(status=status, contact=contact):
                    system, tid = assigned_system()
                    if status == "processing":
                        system.act("worker-a", "start", tid)
                    before = deepcopy(system.state)
                    ticket = system.act("worker-a", "set_contact", tid, at=540, contact_at=contact)
                    self.assertEqual(ticket["expected_contact"], contact)
                    self.assertEqual(ticket["status"], status)
                    self.assertEqual(len(ticket["history"]), len(before["tickets"][0]["history"]) + 1)
                    self.assertEqual(resident_detail(ticket, "resident-a")["contact_time"], contact)

    def test_rejected_updates_preserve_previous_schedule_and_history(self):
        system, tid = assigned_system()
        system.act("worker-a", "set_contact", tid, contact_at=630)
        for actor, contact in [(actor, 650) for actor in ("worker-b", "resident-a", "resident-b", "dispatcher", "unknown")]:
            with self.subTest(actor=actor):
                before = deepcopy(system.state)
                with self.assertRaises(ValueError):
                    system.act(actor, "set_contact", tid, contact_at=contact)
                self.assertEqual(system.state, before)
        for contact in (539, 1981, None, True, False, "630", 630.0):
            with self.subTest(contact=contact):
                before = deepcopy(system.state)
                with self.assertRaises(ValueError):
                    system.act("worker-a", "set_contact", tid, contact_at=contact)
                self.assertEqual(system.state, before)

    def test_non_writable_states_reject_without_mutation(self):
        for status in ("submitted", "accepted", "completed", "closed"):
            with self.subTest(status=status):
                system, tid = assigned_system()
                system.state["tickets"][0]["status"] = status
                before = deepcopy(system.state)
                with self.assertRaises(ValueError):
                    system.act("worker-a", "set_contact", tid, contact_at=630)
                self.assertEqual(system.state, before)

    def test_read_is_private_pure_and_hides_schedule_outside_active_states(self):
        for status in STATUS:
            with self.subTest(status=status):
                system, _ = assigned_system()
                ticket = system.state["tickets"][0]
                ticket.update(status=status, expected_contact=630, result="已修复")
                before = deepcopy(system.state)
                detail = resident_detail(ticket, "resident-a")
                self.assertEqual(detail["contact_time"], 630 if status in {"assigned", "processing"} else None)
                self.assertEqual(detail["assignee_name"], "王师傅")
                self.assertEqual(detail["result"], "已修复")
                with self.assertRaises(ValueError):
                    resident_detail(ticket, "resident-b")
                self.assertEqual(system.state, before)

    def test_updated_schedule_survives_save_restore(self):
        system, tid = assigned_system()
        system.act("worker-a", "set_contact", tid, contact_at=630)
        system.act("worker-a", "start", tid)
        system.act("worker-a", "set_contact", tid, contact_at=660)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "orders.json"
            save(path, system.state)
            restored = MaintenanceSystem(load(path))
        self.assertEqual(restored.state, system.state)
        ticket = restored.act("resident-a", "view", tid)
        self.assertEqual(resident_detail(ticket, "resident-a")["contact_time"], 660)
        restored.act("worker-a", "complete", tid, result="更换阀门")
        self.assertIsNone(resident_detail(restored.state["tickets"][0], "resident-a")["contact_time"])
        self.assertEqual(restored.act("resident-a", "close", tid)["status"], "closed")


if __name__ == "__main__":
    unittest.main()
