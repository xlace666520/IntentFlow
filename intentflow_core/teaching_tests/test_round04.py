"""Released only when round 4 starts."""
import unittest
from fixtures import system, ticket
from readmodel import resident_detail

class MaintenanceAcceptance(unittest.TestCase):
    def test_cancel_before_dispatch(self):
        self.assertEqual(system().act("resident-a","cancel","BX-001")["status"],"cancelled")
        with self.assertRaises(ValueError): system("assigned","worker-a").act("resident-a","cancel","BX-001")
        with self.assertRaises(ValueError): system().act("resident-b","cancel","BX-001")
    def test_reopen_requires_owner_and_reason(self):
        s=system("completed","worker-a"); s.state["tickets"][0]["expected_contact"]=630
        with self.assertRaises(ValueError): s.act("resident-a","reopen","BX-001",result="")
        with self.assertRaises(ValueError): s.act("resident-b","reopen","BX-001",result="仍漏水")
        t=s.act("resident-a","reopen","BX-001",result="仍漏水")
        self.assertEqual(t["status"],"processing"); self.assertEqual(t["assignee"],"worker-a")
        self.assertIsNone(t.get("expected_contact"))
    def test_cancelled_does_not_promise(self):
        t=ticket("cancelled"); t["expected_contact"]=630
        self.assertIsNone(resident_detail(t,"resident-a")["contact_time"])



"""Fourth-round state, history, legacy records and recovery acceptance."""
import json
import shutil
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from maintenance import MaintenanceSystem, STATUS
from readmodel import resident_detail
from storage import load, save


def prepared(status="submitted"):
    system = MaintenanceSystem()
    ticket = system.act("resident-a", "submit", title="漏水", location="201")
    tid = ticket["id"]
    if status in {"accepted", "assigned", "processing", "completed", "closed"}:
        system.act("dispatcher", "accept", tid)
    if status in {"assigned", "processing", "completed", "closed"}:
        system.act("dispatcher", "assign", tid)
    if status in {"processing", "completed", "closed"}:
        system.act("worker-a", "start", tid)
    if status in {"completed", "closed"}:
        system.act("worker-a", "complete", tid, result="更换阀门")
    if status == "closed":
        system.act("resident-a", "close", tid)
    if status == "cancelled":
        system.act("resident-a", "cancel", tid)
    return system, tid


class MaintenanceContract(unittest.TestCase):
    def test_owner_cancels_both_predispatch_states(self):
        for status in ("submitted", "accepted"):
            with self.subTest(status=status):
                system, tid = prepared(status)
                before = deepcopy(system.state["tickets"][0])
                ticket = system.act("resident-a", "cancel", tid)
                self.assertEqual(ticket["status"], "cancelled")
                self.assertEqual(ticket["history"][:-1], before["history"])
                self.assertEqual(ticket["history"][-1]["event"], "cancel")
                self.assertEqual(ticket["id"], before["id"])
                detail = resident_detail(ticket, "resident-a")
                self.assertEqual(detail["status"], "已取消")
                self.assertIsNone(detail["contact_time"])

    def test_cancel_rejections_preserve_state_and_history(self):
        for status in STATUS:
            for actor in ("resident-a", "resident-b", "dispatcher", "worker-a", "unknown"):
                if actor == "resident-a" and status in {"submitted", "accepted"}:
                    continue
                with self.subTest(status=status, actor=actor):
                    system, tid = prepared(status)
                    before = deepcopy(system.state)
                    with self.assertRaises(ValueError):
                        system.act(actor, "cancel", tid)
                    self.assertEqual(system.state, before)

    def test_reopen_retains_result_reason_owner_and_prior_history(self):
        system, tid = prepared("completed")
        system.state["tickets"][0]["expected_contact"] = 630
        before = deepcopy(system.state["tickets"][0])
        ticket = system.act("resident-a", "reopen", tid, result=" 仍漏水 ")
        self.assertEqual(ticket["status"], "processing")
        self.assertEqual(ticket["assignee"], "worker-a")
        self.assertEqual(ticket["owner"], "resident-a")
        self.assertEqual(ticket["result"], before["result"])
        self.assertEqual(ticket["history"][:-1], before["history"])
        self.assertEqual(ticket["history"][-1]["reason"], "仍漏水")
        self.assertEqual(ticket["history"][-1]["previous_result"], "更换阀门")
        self.assertIsNone(ticket.get("expected_contact"))
        self.assertIsNone(resident_detail(ticket, "resident-a")["contact_time"])

    def test_reopen_rejections_preserve_state_and_history(self):
        for status in STATUS:
            for actor in ("resident-a", "resident-b", "dispatcher", "worker-a", "unknown"):
                if actor == "resident-a" and status == "completed":
                    continue
                with self.subTest(status=status, actor=actor):
                    system, tid = prepared(status)
                    before = deepcopy(system.state)
                    with self.assertRaises(ValueError):
                        system.act(actor, "reopen", tid, result="仍漏水")
                    self.assertEqual(system.state, before)
        for reason in ("", " \t", None, True, False, 0):
            with self.subTest(reason=reason):
                system, tid = prepared("completed")
                before = deepcopy(system.state)
                with self.assertRaises(ValueError):
                    system.act("resident-a", "reopen", tid, result=reason)
                self.assertEqual(system.state, before)

    def test_repeated_repair_preserves_all_results_and_can_close(self):
        system, tid = prepared("completed")
        for reason, result in (("仍漏水", "更换接头"), ("接头松动", "重新固定")):
            system.act("resident-a", "reopen", tid, result=reason)
            system.act("worker-a", "set_contact", tid, contact_at=660)
            self.assertEqual(resident_detail(system.state["tickets"][0], "resident-a")["contact_time"], 660)
            system.act("worker-a", "complete", tid, result=result)
            self.assertIsNone(resident_detail(system.state["tickets"][0], "resident-a")["contact_time"])
        ticket = system.act("resident-a", "close", tid)
        self.assertEqual(ticket["status"], "closed")
        self.assertEqual([h["result"] for h in ticket["history"] if h["event"] == "complete"],
                         ["更换阀门", "更换接头", "重新固定"])
        self.assertEqual([h["reason"] for h in ticket["history"] if h["event"] == "reopen"], ["仍漏水", "接头松动"])

    def test_legacy_record_roundtrip_preserves_all_existing_fields(self):
        for status in ("assigned", "completed", "closed", "cancelled"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as folder:
                system, tid = prepared(status)
                ticket = system.state["tickets"][0]
                ticket.pop("expected_contact", None)
                ticket["legacy_note"] = "保留旧系统备注"
                original = deepcopy(system.state)
                path = Path(folder) / "orders.json"
                path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
                restored = MaintenanceSystem(load(path))
                detail = resident_detail(restored.act("resident-a", "view", tid), "resident-a")
                self.assertIsNone(detail["contact_time"])
                self.assertEqual(restored.state, original)
                save(path, restored.state)
                self.assertEqual(load(path), original)
                with self.assertRaises(ValueError):
                    resident_detail(ticket, "resident-b")

    def test_corrupt_file_is_retained_until_explicit_backup_restore(self):
        system, _ = prepared("completed")
        for damaged in (b'{"tickets":', b'[]', b'{"tickets":{},"next_number":1}', b'\xff\xfe'):
            with self.subTest(damaged=damaged), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "orders.json"
                backup = Path(folder) / "orders.backup.json"
                save(path, system.state)
                shutil.copyfile(path, backup)
                path.write_bytes(damaged)
                for operation in (lambda: load(path), lambda: save(path, system.state)):
                    with self.assertRaises(ValueError):
                        operation()
                    self.assertEqual(path.read_bytes(), damaged)
                shutil.copyfile(path, Path(folder) / "orders.damaged")
                shutil.copyfile(backup, path)
                self.assertEqual(load(path), system.state)
                self.assertEqual((Path(folder) / "orders.damaged").read_bytes(), damaged)

    def test_invalid_save_does_not_overwrite_valid_data(self):
        system, _ = prepared("completed")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "orders.json"
            save(path, system.state)
            original = path.read_bytes()
            for invalid in (None, {}, {"tickets": {}, "next_number": 1}, {"tickets": [], "next_number": True}):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    save(path, invalid)
                self.assertEqual(path.read_bytes(), original)

    def test_replace_failure_retains_original_and_cleans_temporary_file(self):
        system, tid = prepared("completed")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "orders.json"
            save(path, system.state)
            original = path.read_bytes()
            system.act("resident-a", "reopen", tid, result="仍漏水")
            with patch("storage.os.replace", side_effect=OSError("模拟替换失败")):
                with self.assertRaises(OSError):
                    save(path, system.state)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(folder).glob("*.tmp")), [])
            save(path, system.state)
            self.assertEqual(load(path), system.state)


if __name__ == "__main__":
    unittest.main()
