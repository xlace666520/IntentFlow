"""Fourth-round acceptance tests installed only with an approved maintenance contract."""
from copy import deepcopy
import unittest

from fixtures import system


OPTION = "pending"


class MaintenanceEventAcceptance(unittest.TestCase):
    @unittest.skipUnless(OPTION == 'A', '方案 A 维护合同')
    def test_a_service_window_preserves_prior_schedule(self):
        legacy = system('assigned','worker-a')
        legacy.act('worker-a','set_contact','BX-001',at=100,contact_at=350)
        self.assertEqual(legacy.act('resident-a','view','BX-001',at=780)['expected_contact'],350)
        current = system('assigned','worker-a')
        before = deepcopy(current.state)
        with self.assertRaises(ValueError):
            current.act('worker-a','set_contact','BX-001',at=780,contact_at=1261)
        self.assertEqual(current.state,before)
        self.assertEqual(current.act('worker-a','set_contact','BX-001',at=780,contact_at=1260)['expected_contact'],1260)

    @unittest.skipUnless(OPTION == 'B', '方案 B 维护合同')
    def test_b_classifies_new_rescheduling_with_authorized_values(self):
        current = system('assigned','worker-a')
        current.act('worker-a','set_contact','BX-001',at=100,contact_at=120)
        before = deepcopy(current.state)
        with self.assertRaises(ValueError):
            current.act('worker-a','reschedule','BX-001',at=110,contact_at=180,result='核对后改约',category='unknown')
        self.assertEqual(current.state,before)
        revised = current.act('worker-a','reschedule','BX-001',at=110,contact_at=180,result='零件尚未到齐',category='parts_preparation')
        self.assertEqual(revised['contact_history'][-1]['category'],'parts_preparation')

    @unittest.skipUnless(OPTION == 'C', '方案 C 维护合同')
    def test_c_grace_period_and_legacy_strict_read(self):
        current = system('assigned','worker-a')
        current.act('worker-a','set_contact','BX-001',at=540,contact_at=600)
        before = deepcopy(current.state)
        self.assertEqual(current.overdue('dispatcher',at=615),[])
        self.assertEqual([row['id'] for row in current.overdue('dispatcher',at=616)],['BX-001'])
        self.assertEqual(current.overdue('dispatcher',at=600,grace_minutes=0),[])
        self.assertEqual([row['id'] for row in current.overdue('dispatcher',at=601,grace_minutes=0)],['BX-001'])
        for bad in (True,-1,1.5):
            with self.assertRaises(ValueError):
                current.overdue('dispatcher',at=616,grace_minutes=bad)
        self.assertEqual(current.state,before)
