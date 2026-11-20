"""Published only for contact rescheduling; also protects inherited round four."""
import unittest
from copy import deepcopy
from fixtures import system
from storage import save, load
from pathlib import Path
from tempfile import TemporaryDirectory

class RescheduleAcceptance(unittest.TestCase):
    def test_authorized_reschedule_keeps_two_ordered_records(self):
        s=system('assigned','worker-a')
        s.act('worker-a','set_contact','BX-001',at=100,contact_at=120)
        s.act('worker-a','reschedule','BX-001',at=110,contact_at=180,result='居民提出改约')
        t=s.act('worker-a','reschedule','BX-001',at=115,contact_at=200,result='核对后调整')
        self.assertEqual(t['contact_history'],[
            {'actor':'worker-a','at':110,'old_time':120,'new_time':180,'reason':'居民提出改约'},
            {'actor':'worker-a','at':115,'old_time':180,'new_time':200,'reason':'核对后调整'}])
        before=deepcopy(s.state)
        with self.assertRaises(ValueError):s.act('worker-a','set_contact','BX-001',at=116,contact_at=210)
        self.assertEqual(s.state,before)
        with TemporaryDirectory() as d:
            p=Path(d)/'state.json';save(p,s.state)
            self.assertEqual(load(p),s.state)

    def test_invalid_changes_are_side_effect_free(self):
        for actor,at,value,reason in [('worker-b',110,180,'改约'),('worker-a',110,180,''),('worker-a',110,109,'改约'),('worker-a',110,1551,'改约'),('worker-a',110,True,'改约')]:
            s=system('assigned','worker-a')
            s.act('worker-a','set_contact','BX-001',at=100,contact_at=120)
            before=deepcopy(s.state)
            with self.assertRaises(ValueError):s.act(actor,'reschedule','BX-001',at=at,contact_at=value,result=reason)
            self.assertEqual(s.state,before)
        for status in ('submitted','accepted','completed','closed'):
            s=system(status,'worker-a');before=deepcopy(s.state)
            with self.assertRaises(ValueError):s.act('worker-a','reschedule','BX-001',at=110,contact_at=180,result='改约')
            self.assertEqual(s.state,before)

    def test_old_ticket_has_no_fabricated_reschedule_history(self):
        s=system('assigned','worker-a')
        before=deepcopy(s.state)
        with self.assertRaises(ValueError):s.act('worker-a','reschedule','BX-001',at=110,contact_at=180,result='改约')
        self.assertEqual(s.state,before)
