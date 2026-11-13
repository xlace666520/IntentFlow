import unittest, tempfile
from pathlib import Path
from copy import deepcopy
from maintenance import MaintenanceSystem
from fixtures import system
from storage import load, save

class Invariants(unittest.TestCase):
    def test_input_is_required(self):
        for title,location in [("","201"),("漏水"," ")]:
            with self.assertRaises(ValueError): MaintenanceSystem().act("resident-a","submit",title=title,location=location)
    def test_result_is_required_and_unchanged(self):
        s=system("processing","worker-a"); before=deepcopy(s.state)
        with self.assertRaises(ValueError): s.act("worker-a","complete","BX-001",result=" ")
        self.assertEqual(s.state,before)
    def test_illegal_state_cannot_close(self):
        with self.assertRaises(ValueError): system().act("resident-a","close","BX-001")
    def test_read_does_not_write(self):
        s=system(); before=deepcopy(s.state); s.act("resident-a","view","BX-001"); self.assertEqual(s.state,before)
    def test_save_restore(self):
        s=system("closed","worker-a")
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"orders.json"; save(path,s.state)
            self.assertEqual(load(path),s.state)
            self.assertEqual(MaintenanceSystem(load(path)).act("resident-a","view","BX-001")["status"],"closed")

if __name__ == "__main__": unittest.main()
