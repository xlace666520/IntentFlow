"""Published only for dispatcher overdue review; queries never mutate state."""
import unittest
from copy import deepcopy
from fixtures import system

class OverdueAcceptance(unittest.TestCase):
    def test_strict_boundary_readonly_and_terminal_removal(self):
        s=system('assigned','worker-a')
        s.act('worker-a','set_contact','BX-001',at=100,contact_at=120)
        before=deepcopy(s.state)
        self.assertEqual(s.overdue('dispatcher',at=120),[])
        self.assertEqual([t['id'] for t in s.overdue('dispatcher',at=121)],['BX-001'])
        self.assertEqual(s.overdue('dispatcher',at=121),s.overdue('dispatcher',at=121))
        self.assertEqual(s.state,before)
        s.act('worker-a','start','BX-001',at=122)
        s.act('worker-a','complete','BX-001',at=123,result='已维修')
        self.assertEqual(s.overdue('dispatcher',at=124),[])

    def test_invalid_identity_time_legacy_and_return_copy(self):
        s=system('assigned','worker-a');before=deepcopy(s.state)
        self.assertEqual(s.overdue('dispatcher',at=121),[])
        for actor in ('resident-a','resident-b','worker-a','worker-b','missing'):
            with self.assertRaises(ValueError):s.overdue(actor,at=121)
        for at in (True,False,121.0,-1,None):
            with self.assertRaises(ValueError):s.overdue('dispatcher',at=at)
        self.assertEqual(s.state,before)
        s.act('worker-a','set_contact','BX-001',at=100,contact_at=120)
        rows=s.overdue('dispatcher',at=121);rows[0]['status']='tampered'
        self.assertEqual(s.state['tickets'][0]['status'],'assigned')
