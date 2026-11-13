"""Released only when round 3 starts."""
import unittest
from copy import deepcopy
from fixtures import system, ticket
from readmodel import resident_detail

class ContactAcceptance(unittest.TestCase):
    def test_contact_owned_and_visible(self):
        s=system("assigned","worker-a")
        t=s.act("worker-a","set_contact","BX-001",at=540,contact_at=630)
        self.assertEqual(t["expected_contact"],630)
        self.assertEqual(resident_detail(t,"resident-a")["contact_time"],630)
        with self.assertRaises(ValueError): s.act("worker-b","set_contact","BX-001",at=540,contact_at=650)
    def test_invalid_time(self):
        for contact in (539,1981,None,True):
            with self.assertRaises(ValueError): system("assigned","worker-a").act("worker-a","set_contact","BX-001",at=540,contact_at=contact)
    def test_legacy_and_terminal(self):
        self.assertIsNone(resident_detail(ticket("assigned","worker-a"),"resident-a")["contact_time"])
        t=ticket("closed","worker-a"); t["expected_contact"]=630
        self.assertIsNone(resident_detail(t,"resident-a")["contact_time"])

    def test_time_endpoints_and_invalid_types_preserve_state(self):
        for value in (540,1980):
            s=system('assigned','worker-a')
            self.assertEqual(s.act('worker-a','set_contact','BX-001',at=540,contact_at=value)['expected_contact'],value)
        for value in (539,1981,None,True,False,630.0,'630'):
            s=system('assigned','worker-a');before=deepcopy(s.state)
            with self.assertRaises(ValueError):s.act('worker-a','set_contact','BX-001',at=540,contact_at=value)
            self.assertEqual(s.state,before)

    def test_actor_state_matrix_and_read_only(self):
        for status in ('submitted','accepted','assigned','processing','completed','closed'):
            for actor in ('resident-a','resident-b','dispatcher','worker-a','worker-b'):
                s=system(status,'worker-a');before=deepcopy(s.state)
                if actor=='worker-a' and status in {'assigned','processing'}:
                    value=s.act(actor,'set_contact','BX-001',contact_at=630)
                    self.assertEqual(resident_detail(value,'resident-a')['contact_time'],630)
                else:
                    with self.assertRaises(ValueError):s.act(actor,'set_contact','BX-001',contact_at=630)
                    self.assertEqual(s.state,before)
            t=ticket(status,'worker-a');t['expected_contact']=630;before=deepcopy(t)
            detail=resident_detail(t,'resident-a')
            self.assertEqual(detail['contact_time'],630 if status in {'assigned','processing'} else None)
            self.assertEqual(t,before)
            with self.assertRaises(ValueError):resident_detail(t,'resident-b')
