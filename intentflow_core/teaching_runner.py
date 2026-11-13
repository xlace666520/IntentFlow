"""Trusted per-round assertions executed against a fixed student-code checkout."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from run_demo import run
from maintenance import MaintenanceSystem
from readmodel import resident_detail
from storage import save,load


def run_round(number):
    if number not in range(1,5):
        raise ValueError('Unknown teaching round')
    output=run()
    system=MaintenanceSystem()
    trace=[]
    checks={}

    def act(actor,event,ticket_id='',**kw):
        ticket=system.act(actor,event,ticket_id,**kw)
        trace.append({'actor':actor,'event':event,'ticket_id':ticket['id'],'status':ticket['status'],
                      'result':ticket.get('result',''),'history':deepcopy(ticket['history'])})
        return ticket

    def refuse(actor,event,ticket_id='',**kw):
        before=deepcopy(system.state)
        try:system.act(actor,event,ticket_id,**kw)
        except ValueError as exc:
            assert system.state==before,'Rejected operation changed state'
            trace.append({'actor':actor,'event':event,'ticket_id':ticket_id,'rejected':True,'reason':str(exc)})
        else:raise AssertionError('Invalid operation was accepted')

    ticket=act('resident-a','submit',title='门锁损坏',location='2栋101')
    tid=ticket['id']
    if number>=2:
        detail=resident_detail(ticket,'resident-a')
        assert detail['assignee_name'] in ('',None,'待分派') and detail['result']==''
        trace.append({'actor':'resident-a','event':'read_empty_detail','ticket_id':tid,'detail':detail})
    act('dispatcher','accept',tid);ticket=act('dispatcher','assign',tid)
    refuse('worker-b','start',tid)
    if number>=2:
        before=deepcopy(ticket);detail=resident_detail(ticket,'resident-a')
        assert detail['assignee_name'] and ticket==before
        try:resident_detail(ticket,'resident-b')
        except ValueError:pass
        else:raise AssertionError('Another owner read the ticket')
        trace.append({'actor':'resident-a','event':'read_detail','ticket_id':tid,'detail':detail})
        checks['detail_read_only_and_owner']=True
    if number>=3:
        for value in (540,1980,630):
            ticket=act('worker-a','set_contact',tid,at=540,contact_at=value)
            assert resident_detail(ticket,'resident-a')['contact_time']==value
        refuse('worker-b','set_contact',tid,contact_at=630)
        for value in (539,1981,True,630.0,None):
            refuse('worker-a','set_contact',tid,contact_at=value)
        trace.append({'actor':'resident-a','event':'read_contact','ticket_id':tid,'detail':resident_detail(ticket,'resident-a')})
        checks['contact_permissions_types_endpoints']=True
    if number>=4:
        refuse('resident-a','cancel',tid)
    act('worker-a','start',tid)
    ticket=act('worker-a','complete',tid,result='更换锁芯')
    if number>=2:
        detail=resident_detail(ticket,'resident-a');assert detail['result']=='更换锁芯'
        trace.append({'actor':'resident-a','event':'read_result','ticket_id':tid,'detail':detail})
    if number>=3:
        assert resident_detail(ticket,'resident-a')['contact_time'] is None
        checks['completed_hides_contact']=True
    if number>=4:
        for reason,result in [('仍卡住','再次调整锁芯'),('仍需调整','完成校准')]:
            before=deepcopy(ticket)
            refuse('resident-b','reopen',tid,result=reason)
            refuse('resident-a','reopen',tid,result=' ')
            ticket=act('resident-a','reopen',tid,result=reason)
            assert ticket['status']=='processing' and ticket['assignee']=='worker-a'
            assert ticket['result']==before['result'] and ticket['history'][:-1]==before['history']
            assert ticket['history'][-1]['reason']==reason
            assert ticket['history'][-1]['previous_result']==before['result']
            assert ticket.get('expected_contact') is None
            act('worker-a','set_contact',tid,contact_at=660)
            ticket=act('worker-a','complete',tid,result=result)
        assert [h['result'] for h in ticket['history'] if h['event']=='complete']==['更换锁芯','再次调整锁芯','完成校准']
        assert [h['reason'] for h in ticket['history'] if h['event']=='reopen']==['仍卡住','仍需调整']
        for accepted in (False,True):
            cancelled=act('resident-a','submit',title='重复登记',location='2栋101')
            if accepted:act('dispatcher','accept',cancelled['id'])
            refuse('resident-b','cancel',cancelled['id'])
            cancelled=act('resident-a','cancel',cancelled['id'])
            assert cancelled['status']=='cancelled' and resident_detail(cancelled,'resident-a')['contact_time'] is None
        checks['cancellation_repair_history']=True
    ticket=act('resident-a','close',tid)
    assert ticket['status']=='closed'
    if number>=3:assert resident_detail(ticket,'resident-a')['contact_time'] is None
    with tempfile.TemporaryDirectory(prefix='intentflow-business-state-') as folder:
        path=Path(folder)/'orders.json'
        save(path,system.state);restored=MaintenanceSystem(load(path))
        assert restored.state==system.state
        assert restored.act('resident-a','view',tid)['status']=='closed'
        checks['round_state_roundtrip']=True
        if number>=4:
            legacy=deepcopy(system.state)
            for value in legacy['tickets']:value.pop('expected_contact',None)
            old=Path(folder)/'legacy.json';save(old,legacy)
            restored=MaintenanceSystem(load(old))
            assert resident_detail(restored.act('resident-a','view',tid),'resident-a')['contact_time'] is None
            save(old,restored.state);assert load(old)==legacy
            checks['legacy_roundtrip']=True
            damaged=Path(folder)/'damaged.json';save(damaged,system.state)
            backup=damaged.read_bytes();bad=b'{"tickets":'
            damaged.write_bytes(bad)
            for operation in (lambda:load(damaged),lambda:save(damaged,system.state)):
                try:operation()
                except ValueError:pass
                else:raise AssertionError('Damaged data silently replaced')
                assert damaged.read_bytes()==bad
            (Path(folder)/'damaged-original.bin').write_bytes(damaged.read_bytes())
            damaged.write_bytes(backup);assert load(damaged)==system.state
            checks['damaged_data_preserved_and_backup_restored']=True
    output.update(round=number,round_trace=trace,round_checks=checks,state=system.state,
                  persistence_scope='current_round_state',
                  metrics={'core_closed':1,'persistence_ok':1,
                           'rejected_invalid':sum(bool(x.get('rejected')) for x in output.get('trace',[])+trace)})
    return output


if __name__=='__main__':
    print(json.dumps(run_round(int(sys.argv[1])),ensure_ascii=False))
