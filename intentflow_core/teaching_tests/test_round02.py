"""Released only when round 2 starts."""
import unittest
from copy import deepcopy
from fixtures import ticket
from readmodel import resident_detail
from maintenance import ACTORS

class FeedbackAcceptance(unittest.TestCase):
    def test_owner_can_read_assignee_and_result(self):
        t=ticket("completed","worker-a"); t["result"]="更换阀门"
        before=deepcopy(t); detail=resident_detail(t,"resident-a")
        self.assertEqual(detail["assignee_name"],ACTORS["worker-a"][1])
        self.assertEqual(detail["result"],t["result"])
        self.assertEqual(t,before)
    def test_empty_and_other_owner(self):
        t=ticket()
        self.assertIn(resident_detail(t,"resident-a")["assignee_name"],("",None,"待分派"))
        self.assertEqual(resident_detail(t,"resident-a")["result"],"")
        with self.assertRaises(ValueError): resident_detail(t,"resident-b")
