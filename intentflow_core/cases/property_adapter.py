"""Property repair case integration and workbench metadata."""
import sys
from pathlib import Path
from shutil import copy2
from threading import Event


ACTION_LABELS = {
    'submit':'提交报修', 'accept':'受理', 'assign':'派单', 'start':'开始处理', 'complete':'提交维修结果',
    'close':'居民确认', 'view':'查看', 'set_contact':'填写联系安排', 'cancel':'取消',
    'reopen':'返修', 'reschedule':'带理由改约', 'overdue':'查询逾期复核名单',
}


class PropertyCaseAdapter:
    case_id = adapter_id = 'property-management'

    def create_case_project(self, service, name, description, ai, agile):
        from intentflow_core.property_teaching import create_property
        return create_property(service, name, description, ai, agile)

    def contract(self, project, round_no=None):
        from intentflow_core.case_contracts import property_contract
        return property_contract(project, round_no)

    def material_manifest(self, root, round_no):
        from intentflow_core.case_materials import catalog
        return [row for row in catalog(root) if row['round'] == round_no]

    def decision_options(self, root):
        from intentflow_core.decision_contracts import OPTIONS
        return OPTIONS

    def compile_decision_contract(self, option_id, round_no):
        from intentflow_core.decision_contracts import compile_contract
        return compile_contract(option_id, round_no)

    def prototype_initial_state(self, round_no, contract):
        from intentflow_core.prototype_contracts import initial_state
        return initial_state(round_no) if contract['strict'] else {'tickets':[], 'next_number':1}

    def prototype_action(self, state, round_no, contract, payload):
        from intentflow_core.property_behavior import simulate
        if (payload['event'] == 'set_contact' and round_no < 3) or (
                payload['event'] in {'cancel', 'reopen'} and round_no < 4):
            raise ValueError('该操作不属于本轮材料和需求范围')
        return simulate(state, payload, contract.get('option_id', 'A'))

    def reference_files(self, root, round_no, option_id=None, maintenance_revision=None):
        sources = [root/'intentflow_core/reference_solutions']
        if option_id in {'B', 'C'}:
            sources[0] = sources[0]/f'option-{option_id}'
        sources[0] = sources[0]/f'round-{round_no:02}'
        if maintenance_revision:
            sources.append(root/'intentflow_core/reference_solutions/maintenance'/option_id)
        return {file.relative_to(folder).as_posix(): file.read_text(encoding='utf-8')
                for folder in sources for file in sorted(folder.rglob('*.py'))}

    def run_round_verification_fixture(self, repo_copy, round_no, contract, event_fixture=None):
        from adapters.execution import bounded_run
        root = Path(__file__).resolve().parents[2]
        copy2(root/'intentflow_core/teaching_runner.py', repo_copy/'__teaching_run.py')
        command = [sys.executable, '-B', '__teaching_run.py', str(round_no), contract.get('option_id','A')]
        if contract.get('maintenance_revision'):
            command.append(contract['maintenance_revision'])
        return bounded_run(command, repo_copy, Event(), timeout=30)

    def stage_sample(self, round_no, stage, option_id=None):
        from intentflow_core.learning_samples import sample_for
        return sample_for(round_no, stage, option_id or 'A')

    def workspace(self, contract):
        from intentflow_core.property_behavior import ACTORS, STATUS
        round_no = contract['round']
        option = contract.get('option_id')
        by_role = {
            'resident':['submit', 'view', 'close'],
            'dispatcher':['accept', 'assign'],
            'worker':['start', 'complete'],
        }
        if round_no >= 3:
            by_role['worker'].insert(-1, 'set_contact')
        if round_no >= 4:
            by_role['resident'].extend(['cancel', 'reopen'])
        if option == 'B':
            by_role['worker'].insert(-1, 'reschedule')
        if option == 'C':
            by_role['dispatcher'].append('overdue')
        return {
            'title':'青禾社区', 'accessible_name':'物业分轮实践', 'entity_label':'工单',
            'intro':'完成提交、受理、派单、处理与居民确认。首轮围绕核心闭环组织需求、实现、测试和运行。',
            'actors':[{'id':key,'role':role,'name':name} for key,(role,name) in ACTORS.items()],
            'statuses':STATUS, 'action_labels':ACTION_LABELS, 'actions':by_role,
            'columns':[{'key':'id','label':'工单'},{'key':'title','label':'内容'},
                       {'key':'status','label':'状态'},{'key':'assignee','label':'负责人'}],
            'defaults':{'actor':'resident-a', 'ticket_id':'', 'title':'厨房漏水', 'location':'1栋201',
                        'assignee':'worker-a', 'at':540, 'contact_at':630, 'result':''},
            'sample_result':'更换阀门',
        }
