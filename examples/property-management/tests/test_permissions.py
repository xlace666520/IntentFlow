import unittest
from copy import deepcopy
from fixtures import system
from maintenance import MaintenanceSystem
from readmodel import resident_detail

class Permissions(unittest.TestCase):
    def test_only_resident_submits(self):
        with self.assertRaises(ValueError): MaintenanceSystem().act("dispatcher","submit",title="漏水",location="201")
    def test_other_resident_cannot_read(self):
        s=system()
        before=deepcopy(s.state)
        with self.assertRaises(ValueError): s.act("resident-b","view","BX-001")
        with self.assertRaises(ValueError): resident_detail(s.state["tickets"][0],"resident-b")
        self.assertEqual(s.state,before)
    def test_unassigned_worker_cannot_process(self):
        s=system("assigned","worker-a")
        with self.assertRaises(ValueError): s.act("worker-b","start","BX-001")
    def test_only_owner_confirms(self):
        s=system("completed","worker-a")
        with self.assertRaises(ValueError): s.act("resident-b","close","BX-001")
    def test_only_dispatcher_assigns(self):
        s=system("accepted")
        with self.assertRaises(ValueError): s.act("resident-a","assign","BX-001")

if __name__ == "__main__": unittest.main()
