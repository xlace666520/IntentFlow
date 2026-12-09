"""Exercise the current campus submission under a fixed teaching scenario."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from models import new_state
from round1_enrollment import cancel_enrollment, create_activity, enroll_student
from storage import load_state, save_state


def run(number, option):
    state = new_state()
    name = 'workshop'
    create_activity(state,'organizer-1',name,'程序设计工作坊',1)
    first = enroll_student(state,'student-a',name,at=1)
    assert first['status']=='enrolled'
    try:
        enroll_student(state,'student-b',name,at=2)
    except (ValueError, PermissionError):
        pass
    else:
        raise ValueError('已满活动仍接受报名')
    trace = [{'actor':'student-a','event':'enroll','status':'enrolled'}]
    if number>=2:
        from readmodel import student_status_view
        own = student_status_view(state,'student-a','student-a',name)
        assert own['status']=='enrolled' and own['remaining_capacity']==0
        try:
            student_status_view(state,'student-a','student-b',name)
        except (ValueError,PermissionError):
            pass
        else:
            raise ValueError('本人查询未拦截越权访问')
        trace.append({'actor':'student-a','event':'view','result':own})
    if number>=3:
        from waitlist import join_waitlist
        join_waitlist(state,'student-b',name,at=3)
        assert student_status_view(state,'student-b','student-b',name)['waitlist_position']==1
    cancel_enrollment(state,'student-a',name,reason='时间冲突',at=10)
    trace.append({'actor':'student-a','event':'cancel','status':'cancelled'})
    if option=='M':
        from waitlist import confirm_offer
        assert student_status_view(state,'student-b','student-b',name)['status']=='pending_confirm'
        confirm_offer(state,'student-b',name,at=15)
    if option=='Q':
        from readmodel import organizer_promotion_view
        evidence = organizer_promotion_view(state,'organizer-1',name)
        assert any(row['student']=='student-b' and row['trigger']=='cancellation' for row in evidence)
    if option:
        assert student_status_view(state,'student-b','student-b',name)['status']=='enrolled'
    if number==4:
        from waitlist import adjust_capacity
        adjust_capacity(state,'organizer-1',name,0,'场地调整',at=20)
        assert student_status_view(state,'student-b','student-b',name)['remaining_capacity']==0
        assert student_status_view(state,'student-b','student-b',name)['status']=='enrolled'
    with TemporaryDirectory() as folder:
        path = Path(folder)/'state.json'
        save_state(state,path)
        restored = load_state(path)
        assert restored == state
    return {'round':number,'option_id':option or None,'persistence_scope':'current_round_state','trace':trace,
            'round_checks':{'round_state_roundtrip':True,'decision_branch':bool(option)},
            'metrics':{'core_closed':1,'persistence_ok':1},'state':restored}


if __name__=='__main__':
    option = None if sys.argv[2]=='COMMON' else sys.argv[2]
    print(json.dumps(run(int(sys.argv[1]),option),ensure_ascii=False,allow_nan=False))
