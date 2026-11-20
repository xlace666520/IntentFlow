"""Round-specific exploration scenarios, shared by the guide and coverage gate."""
from copy import deepcopy

VERSION = "prototype-2"

def step(actor,event,title,accepted=True,ticket_id="BX-001",**extra):
    return {"actor":actor,"event":event,"title":title,"question":"先说明预期结果与依据，再执行并观察。","accepted":accepted,"ticket_id":ticket_id,**extra}

def steps(number,option='A'):
    if number>=3 and option in {'B','C'}:
        base=steps(number,'A')
        if number==3:
            extra=([step('worker-b','reschedule','非负责人改约被拒绝',False,contact_at=660,result='改约'),
                    step('worker-a','reschedule','无理由改约被拒绝',False,contact_at=660,result=''),
                    step('worker-a','reschedule','负责人带理由改约',contact_at=660,result='居民要求调整'),
                    step('resident-a','view','本人查看改约历史')]
                   if option=='B' else [step('resident-a','overdue','居民不能查询客服复核名单',False,at=631),
                    step('dispatcher','overdue','约定时点尚未逾期',at=630),
                    step('dispatcher','overdue','超过约定时点进入复核名单',at=631)])
            return base[:3]+extra+base[3:]
        if option=='B':
            return base[:7]+[step('worker-a','reschedule','返修后改约仍保留历史',ticket_id='BX-002',contact_at=700,result='重新联系')]+base[7:]
        return base+[step('dispatcher','overdue','已确认工单不进入复核名单',at=1000)]
    if number == 1:
        return [step("resident-a","submit","居民提交报修",title_input="厨房漏水",location="1栋201",ticket_id=""),step("dispatcher","accept","客服受理"),step("dispatcher","assign","客服人工派单",assignee="worker-a"),step("worker-b","start","非负责人尝试处理",False),step("worker-a","start","负责人开始处理"),step("worker-a","complete","不填写结果尝试完成",False,result=""),step("worker-a","complete","填写维修结果",result="更换阀门"),step("resident-a","close","本人确认关闭")]
    if number == 2:
        return [step("resident-a","view","查看已派单工单的负责人"),step("resident-a","view","查看已保存的维修结果",ticket_id="BX-002"),step("resident-b","view","其他居民尝试查看",False,ticket_id="BX-002"),step("resident-a","view","查看尚未分派的工单",ticket_id="BX-003")]
    if number == 3:
        return [step("worker-b","set_contact","非负责人尝试填写安排",False,contact_at=630),step("worker-a","set_contact","填写过去时间",False,contact_at=539),step("worker-a","set_contact","负责人填写合法联系安排",contact_at=630),step("resident-a","view","本人查看预计联系时间"),step("worker-a","start","负责人开始处理"),step("worker-a","complete","填写结果进入待确认",result="更换阀门"),step("resident-a","view","待确认工单隐藏联系安排"),step("resident-a","view","旧工单缺少联系字段",ticket_id="BX-004"),step("resident-b","view","其他居民访问被拒绝",False,ticket_id="BX-004")]
    return [step("resident-b","cancel","他人尝试取消",False),step("resident-a","cancel","本人派单前取消"),step("dispatcher","assign","已取消工单不能派单",False),step("resident-b","reopen","他人尝试返修",False,ticket_id="BX-002",result="仍漏水"),step("resident-a","reopen","无原因返修被拒绝",False,ticket_id="BX-002",result=""),step("resident-a","reopen","本人带原因返修",ticket_id="BX-002",result="仍漏水"),step("worker-a","set_contact","原负责人重新安排联系",ticket_id="BX-002",contact_at=660),step("worker-a","complete","再次维修并保留记录",ticket_id="BX-002",result="重新固定接头"),step("resident-a","close","本人确认再次维修结果",ticket_id="BX-002"),step("resident-a","view","读取缺少新字段的旧工单",ticket_id="BX-003"),step("resident-b","view","旧工单仍保留本人访问限制",False,ticket_id="BX-003")]

def initial_state(number):
    if number == 1:return {"tickets":[],"next_number":1}
    def ticket(number,status,assignee="",result=""):
        return {"id":f"BX-{number:03}","owner":"resident-a","title":"厨房漏水","location":"1栋201","status":status,"assignee":assignee,"result":result,"history":[]}
    if number == 2:
        tickets=[ticket(1,"assigned","worker-a"),ticket(2,"completed","worker-a","更换阀门"),ticket(3,"submitted")]
    elif number == 3:
        tickets=[ticket(1,"assigned","worker-a"),ticket(2,"completed","worker-a","更换阀门"),ticket(3,"closed","worker-a","更换阀门"),ticket(4,"assigned","worker-a")]
    else:
        tickets=[ticket(1,"submitted"),ticket(2,"completed","worker-a","更换阀门"),ticket(3,"closed","worker-a","旧维修记录")]
        tickets[1]["expected_contact"]=630
    return {"tickets":tickets,"next_number":len(tickets)+1}

def progress(events,guide):
    index=0
    for event in events:
        if index>=len(guide):break
        expected=guide[index]
        if any(event.get(k)!=expected[k] for k in ("actor","event","accepted")):continue
        if expected.get("ticket_id") and event.get("ticket_id")!=expected["ticket_id"]:continue
        if any(event.get(k)!=expected[k] for k in ("result","contact_at","at") if k in expected):continue
        index+=1
    return index

def detail(ticket,number,option='A'):
    from intentflow_core.property_behavior import ACTORS,STATUS
    value={"number":ticket["id"],"title":ticket["title"],"status":STATUS[ticket["status"]]}
    if number>=2:
        assignee=ACTORS.get(ticket.get("assignee"))
        value.update(assignee_name=assignee[1] if assignee else "待分派",result=ticket.get("result", ""))
    if number>=3:value["contact_time"]=ticket.get("expected_contact") if ticket["status"] in {"assigned","processing"} else None
    if option=='B':value['contact_history']=deepcopy(ticket.get('contact_history',[]))
    return deepcopy(value)
