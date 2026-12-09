"""Independent teaching simulation, with no access to a student's repository."""
from copy import deepcopy

from pydantic import BaseModel, ConfigDict, Field, StrictInt


STUDENTS = {'student-a','student-b','student-c'}
ORGANIZER = 'organizer-1'
DEFAULT = {'actor':ORGANIZER,'activity_id':'workshop-01','title':'校园工作坊','capacity':1,
           'at':0,'reason':'','target_student':'student-a'}


class Action(BaseModel):
    model_config = ConfigDict(extra='forbid')
    actor: str
    event: str
    activity_id: str = Field(default='workshop-01',min_length=1,max_length=100)
    title: str = Field(default='校园工作坊',max_length=200)
    capacity: StrictInt = Field(default=1,ge=0,le=10000)
    at: StrictInt = Field(default=0,ge=0,le=1000000)
    reason: str = Field(default='',max_length=3000)
    target_student: str = 'student-a'


def available_actions(number, option):
    student = ['enroll','cancel']
    organizer = ['create']
    if number>=2:
        student.append('view')
    if number>=3:
        student.append('join_waitlist')
        if option=='M':
            student.extend(['confirm_offer','decline_offer'])
            organizer.append('expire_offers')
        if option=='Q':
            organizer.append('promotion_view')
    if number==4:
        organizer.append('adjust_capacity')
    return {'student':student,'organizer':organizer}


def steps(number, option):
    def step(event, actor, title, accepted=True, **fields):
        return {**DEFAULT,'event':event,'actor':actor,'title':title,'accepted':accepted,**fields}
    result = [step('create',ORGANIZER,'校园工作坊'), step('enroll','student-a','学生本人报名')]
    if number==1:
        result.extend([step('enroll','student-b','满员时第二条报名被拒绝',False),
                       step('cancel','student-a','本人取消释放名额')])
    if number==2:
        result.extend([step('view','student-a','本人查看报名'),step('view','student-b','跨学生查询被拒绝',False)])
    if number>=3:
        result.extend([step('join_waitlist','student-b','满员后加入候补'),
            step('join_waitlist','student-b','拒绝重复加入候补',False),
            step('cancel','student-a','退选并观察方案递补',at=10)])
        if option=='M':
            result.append(step('confirm_offer','student-b','在确认窗口内本人转正',at=15))
        if option=='Q':
            result.append(step('promotion_view',ORGANIZER,'查看自动递补日志',at=15))
    if number==4:
        result.extend([step('adjust_capacity','student-a','学生越权修改容量被拒绝',False),
            step('adjust_capacity',ORGANIZER,'组织者按新容量处理历史报名',capacity=0,reason='场地限制',at=20)])
    return result


def occupancy(activity):
    return sum(item['status'] in {'enrolled','pending_confirm'} for item in activity['enrollments'].values())


def promote(activity, option, at, trigger):
    for student in list(activity['waitlist']):
        if occupancy(activity)>=activity['capacity']:
            break
        activity['waitlist'].remove(student)
        record = activity['enrollments'][student]
        if option=='M':
            record.update(status='pending_confirm',offer_at=at,offer_deadline=at+120)
        if option=='Q':
            record.update(status='enrolled',seat_no=activity['next_seat_no'])
            activity['next_seat_no']+=1
            activity['promotion_log'].append({'student':student,'from_status':'waitlisted','to_status':'enrolled',
                                              'at':at,'trigger':trigger})


def act(previous, number, option, payload):
    try:
        detail, new = evaluate(deepcopy(previous),number,option,payload)
        return {'accepted':True,'state':new,'reason':'符合本轮角色与状态规则','detail':detail}
    except (PermissionError, ValueError, KeyError) as error:
        return {'accepted':False,'state':previous,'reason':str(error),'detail':None}


def evaluate(state, number, option, payload):
    actor,event,identifier,at = (payload[key] for key in ('actor','event','activity_id','at'))
    role = 'organizer' if actor==ORGANIZER else 'student' if actor in STUDENTS else ''
    if event not in available_actions(number,option).get(role,[]):
        raise PermissionError('当前身份或轮次未开放这个动作')
    activities = state['activities']
    if event=='create':
        if identifier in activities or payload['capacity']<=0 or not payload['title'].strip():
            raise ValueError('活动须唯一、有标题且初始名额为正整数')
        activities[identifier]={'id':identifier,'title':payload['title'],'capacity':payload['capacity'],
            'enrollments':{},'waitlist':[],'promotion_log':[],'enrollment_history':[],
            'capacity_history':[],'next_seat_no':1}
        return None,state
    if identifier not in activities:
        raise ValueError('请先创建活动')
    activity = activities[identifier]
    records = activity['enrollments']
    current = records.get(actor,{})
    status = current.get('status','not_enrolled')
    remaining = max(activity['capacity']-occupancy(activity),0)
    if event=='view':
        if payload['target_student']!=actor:
            raise PermissionError('学生只可查看本人报名')
        position = activity['waitlist'].index(actor)+1 if actor in activity['waitlist'] else None
        return {'status':status,'seat_no':current.get('seat_no') if status=='enrolled' else None,
                'remaining_capacity':remaining,'waitlist_position':position},state
    if event=='promotion_view':
        return {'promotion_log':deepcopy(activity['promotion_log'])},state
    if event in {'enroll','join_waitlist'}:
        if status in {'enrolled','pending_confirm','waitlisted'} or bool(remaining)!=(event=='enroll'):
            raise ValueError('已有报名或候补，或当前剩余名额与操作条件不符')
        record = {'student':actor,'status':'waitlisted','seat_no':None,'at':at}
        if event=='enroll':
            record.update(status='enrolled',seat_no=activity['next_seat_no'])
            activity['next_seat_no']+=1
        else:
            activity['waitlist'].append(actor)
        records[actor]=record
    elif event=='cancel':
        if status!='enrolled':
            raise ValueError('只有本人有效报名可取消')
        current.update(status='cancelled',at=at,reason=payload['reason'])
        activity['enrollment_history'].append(deepcopy(current))
        promote(activity,option,at,'cancellation')
    elif event in {'confirm_offer','decline_offer'}:
        if status!='pending_confirm' or at>current['offer_deadline']:
            raise ValueError('没有本人可在该时点确认或放弃的预留')
        if event=='confirm_offer':
            current.update(status='enrolled',seat_no=activity['next_seat_no'])
            activity['next_seat_no']+=1
        else:
            current.update(status='declined',reason=payload['reason'])
            promote(activity,option,at,'decline')
    elif event=='expire_offers':
        for entry in records.values():
            if entry['status']=='pending_confirm' and at>entry['offer_deadline']:
                entry.update(status='declined')
        promote(activity,option,at,'expiry')
    elif event=='adjust_capacity':
        if not payload['reason'].strip():
            raise ValueError('容量调整需要填写原因')
        before = activity['capacity']
        activity['capacity'] = payload['capacity']
        activity['capacity_history'].append({'old_capacity':before,'new_capacity':activity['capacity'],
                                             'at':at,'reason':payload['reason']})
        if activity['capacity']>before:
            promote(activity,option,at,'capacity_expansion')
    return None,state


def candidate(skill, contract, sources):
    from intentflow_core.property_teaching import evidence_excerpts

    title, task, goal = (contract[key] for key in ('title','task','goal'))
    requirements = contract.get('requirements',[goal])
    return {
        'project-understanding':{'stakeholders':['报名学生','活动组织者'],'system_boundary':goal,
            'core_modules':['活动报名','本人状态查询','候补和本地恢复'],'business_objects':['活动','名额','报名记录'],
            'repository_structure':['round1_enrollment.py','readmodel.py','waitlist.py','storage.py','tests/'],
            'workflow':goal,'constraints':['受控逻辑时间和单机教学场景'],'unknown_questions':['真实排队和到场结果尚需观察']},
        'evidence-analysis':{'title':title,'problem_statement':goal,'supporting_evidence':evidence_excerpts(sources),
            'affected_area':task,'unknown_questions':['现有实现需实际复验'],'rationale':'区分模拟材料和执行观察',
            'observation':goal,'affected_users':'报名学生和组织者','current_state':'起始提交行为待实际核对',
            'expected_state':goal,'sufficiency':'教学场景与实际执行分别核对','impact':'影响报名和名额分配'},
        'requirement-engineering':{'title':title,'user_need':goal,'functional_requirements':requirements,
            'quality_requirements':['受控容量，防止越权和无效状态写入'],'business_rules':requirements,
            'constraints':['不推断真实校园使用和长期收益'],'success_criteria':['合同保护与本轮验收均有实际执行结果'],
            'why_change':goal,'decision':'GO'},
        'intent-design':{'title':title+'工程设计','goal':goal, 'protected_behavior':['先前已确认行为'],
            'invariants':['容量与报名状态一致，越权与无效条件拒绝'],'acceptance':requirements,
            'acceptance_criteria':['执行本轮和前轮回归并保留记录'],'open_questions':['实际校务和真实用户结果尚未观察'],
            'rationale':task,**{key:contract[key] for key in ('allowed_scope','protected_scope','field_target',
                'preservation_tests','invariant_tests','acceptance_tests')}},
        'outcome-evaluation':{'title':title+'运行评估','effect_gap':'依据实际执行证据填写差异',
            'new_problem':'','issue_scope':'BACKLOG','recommended_action':'OBSERVE','rationale':'先核对固定提交和指标'},
    }.get(skill,{})
