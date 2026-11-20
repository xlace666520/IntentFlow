"""Finite, author-owned contact plans. No executable configuration from students."""
from copy import deepcopy
import hashlib
from pathlib import Path
from intentflow_core.versioning import digest

OPTIONS = {
    'A': {'id':'A','title':'展示预计联系时间','goal':'负责人填写联系安排，居民查看本人有效工单的预计联系时间',
          'tradeoff':'改动较少；改约追溯和逾期跟进仍由人工处理。',
          'requirements':['保留权限、整数分钟、24小时端点与旧字段兼容','有效状态本人查看预计联系时间；终态隐藏'],
          'maintenance':'取消、返修及终态下保留原有联系展示规则。'},
    'B': {'id':'B','title':'增加改约记录','goal':'联系安排改约必须填写理由，并保存前后时间、操作人及历史',
          'tradeoff':'可追溯修改；增加历史保存、权限和恢复检查。',
          'requirements':['继承预计联系安排及全部公共权限时间规则','首次使用set_contact；已有安排必须通过reschedule填写非空理由',
                          'contact_history追加actor、at、old_time、new_time、reason；本人只读查看；拒绝不写入'],
          'maintenance':'取消、返修和再次维修不删除改约历史；与维修结果历史分别保存。'},
    'C': {'id':'C','title':'增加逾期人工复核','goal':'客服按当前业务时间查看逾期联系工单，终态移出名单',
          'tradeoff':'帮助发现待跟进工单；增加时间边界、只读权限和恢复重算检查。',
          'requirements':['继承预计联系安排及全部公共权限时间规则','MaintenanceSystem.overdue仅允许dispatcher，at须为非负整数且排除bool',
                          '仅assigned/processing且整数expected_contact严格小于at时入列；返回副本且不写状态'],
          'maintenance':'终态移出、旧字段不误报；恢复后用同一逻辑时钟重新计算。'},
}
VERSION = 'property-decision-1'


def resources(root, option):
    if option not in OPTIONS:
        raise ValueError('请选择已登记的A、B或C方案')
    if option == 'A': return {}
    path=Path(root)/'intentflow_core/teaching_tests'/f'test_option_{option}.py'
    return {f'tests/test_option_{option}.py':path.read_text(encoding='utf-8')}


def compile_contract(option, number=3):
    from intentflow_core.case_contracts import definition
    if option not in OPTIONS or number not in (3,4):
        raise ValueError('未登记的方案或教学轮次')
    result=definition(number)
    plan=OPTIONS[option]
    result.update(option_id=option,version=f'{VERSION}-{option}-r{number}',
                  title=(plan['title'] if number==3 else '维护'+plan['title']+'及取消返修'),
                  goal=plan['goal'] if number==3 else '本人派单前取消、带原因返修；'+plan['maintenance'],
                  task=('；'.join(plan['requirements']) if number==3 else result['task']+'；'+plan['maintenance']),
                  requirements=deepcopy(plan['requirements']),maintenance=plan['maintenance'],
                  required_functions=[['maintenance.py','act'],['readmodel.py','resident_detail']] if number==3 else [['maintenance.py','act']])
    if number==3 and option!='A':result['focus']=['联系','改约' if option=='B' else '逾期']
    if number==4:result['requirements']+=['本人派单前取消；本人待确认带原因返修；保留维修历史、旧数据和损坏保护']
    if option=='C' and number==3:
        result['required_functions'].append(['maintenance.py','overdue'])
    if option!='A':
        result['test_groups'].append({'title':'方案专属验收','pattern':f'test_option_{option}.py'})
    result['contract_hash']=digest(result)
    return result


def snapshot(root, option):
    contracts={str(n):compile_contract(option,n) for n in (3,4)}
    hashes={name:hashlib.sha256(text.encode()).hexdigest() for name,text in resources(root,option).items()}
    return {'option_id':option,'contracts':contracts,'resource_hashes':hashes,
            'hash':digest({'contracts':contracts,'resources':hashes})}
