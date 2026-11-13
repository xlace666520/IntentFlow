import unittest
from maintenance import MaintenanceSystem
from readmodel import resident_detail

class CoreFlow(unittest.TestCase):
    def test_one_order_crosses_all_roles(self):
        s=MaintenanceSystem()
        t=s.act("resident-a","submit",title=" 厨房漏水 ",location=" 1栋201 ")
        self.assertEqual((t["id"],t["title"],t["status"]),("BX-001","厨房漏水","submitted"))
        for actor,event,expected,extra in [("dispatcher","accept","accepted",{}),("dispatcher","assign","assigned",{}),
            ("worker-a","start","processing",{}),("worker-a","complete","completed",{"result":" 已更换阀门 "}),
            ("resident-a","close","closed",{})]:
            t=s.act(actor,event,t["id"],**extra)
            self.assertEqual(t["status"],expected)
        self.assertEqual(t["assignee"],"worker-a")
        self.assertEqual(t["result"],"已更换阀门")
        self.assertEqual(resident_detail(t,"resident-a")["status"],"已关闭")
        self.assertEqual(len(t["history"]),6)

    def test_distinct_ids_and_owned_records(self):
        s=MaintenanceSystem()
        a=s.act("resident-a","submit",title="漏水",location="201")
        b=s.act("resident-b","submit",title="灯坏",location="301")
        self.assertNotEqual(a["id"],b["id"])
        self.assertEqual(b["owner"],"resident-b")

if __name__ == "__main__": unittest.main()
