"""Campus enrollment teaching contracts, materials, and execution bindings."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns
import sys
from threading import Event

from adapters.execution import bounded_run
from adapters.git import commit, git
from intentflow_core.versioning import digest


CASE_ID = 'campus-enrollment'
CASE_VERSION = 'campus-contract-1.0'
ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'examples'/CASE_ID
SOURCE_TESTS = Path(__file__).with_name('campus_tests')
LAB = 'campus-prototype-1'
LABELS = {
    'create':'创建活动', 'enroll':'本人报名', 'cancel':'本人取消', 'view':'查看报名状态',
    'join_waitlist':'加入候补', 'confirm_offer':'本人确认递补', 'decline_offer':'本人放弃递补',
    'expire_offers':'处理超期预留', 'adjust_capacity':'调整活动容量', 'promotion_view':'查看递补日志',
}


@lru_cache(maxsize=1)
def declared_contracts():
    return json.loads((SOURCE/'contracts_and_options.json').read_text(encoding='utf-8'))


class CampusCaseAdapter:
    case_id = adapter_id = CASE_ID
    instance_contract_version = CASE_VERSION

    def create_case_project(self, service, name, description, ai, agile, resource_binding=None):
        from intentflow_core.case_packages import builtin_binding
        from intentflow_core.models import uid
        from intentflow_core.teaching import initialize

        bound = resource_binding or builtin_binding(service.root, CASE_ID)
        goals = [row['title'] for row in declared_contracts()['rounds'].values()]
        project = service.create_project(name or '校园活动报名与候补递补',
            description or '从实名活动报名开始，按四轮验证取消、候补、容量变更及旧档恢复。',
            ai=ai, iteration_count=4, iteration_length_weeks=(agile or {}).get('length_weeks', 2), iteration_goals=goals)
        target = service.data_root/'repositories'/uid()
        copytree(SOURCE,target,ignore=ignore_patterns('case-materials','events','independent-tasks','manifest.json','stage_samples.json',
                                                     'contracts_and_options.json','__pycache__','*.pyc','.git'))
        git(target,'init','-b','main')
        git(target,'add','--','.')
        git(target,'-c','user.name=IntentFlow','-c','user.email=local@intentflow.invalid',
            'commit','-m','增加校园活动报名首轮学生脚手架')
        project.repository = str(target)
        project.source_type = 'case'
        project.details = {**project.details,
            **{key:bound[key] for key in ('case_id','case_version','adapter_id')},
            'case_round_bindings':{str(number):bound for number in range(1,5)},
            'example_kind':CASE_ID, 'instance_id':'campus-enrollment-four-rounds',
            'teaching_mode':True,'teaching_round':1,'teaching_round_status':'ACTIVE',
            'scenario_version':LAB,'contract_version':CASE_VERSION,'decision_workflow':'finite-1',
            'base_commit':commit(target,'HEAD'),
            'agile':{**project.details['agile'],'progress_semantics':'persisted_teaching_rounds'}}
        service.s.flush()
        initialize(service,project.id)
        return project

    def base_contract(self, round_no):
        from intentflow_core.case_contracts import STAGES, command
        info = deepcopy(declared_contracts()['rounds'][str(round_no)])
        scopes = info.pop('allowed')
        modules = ('round1_enrollment.py','readmodel.py','waitlist.py','storage.py','models.py')
        protected = [name for name in modules if name not in scopes]+['tests/**','run_demo.py','README.md','.gitignore']
        fields = [('core_closed','报名核心闭环'),('persistence_ok','保存恢复检查'),('round_contract_ok','当轮与继承验收')]
        metrics = [{'id':key,'title':label,'unit':'0/1','source':'固定提交隔离执行','target':f'{key} == 1'}
                   for key,label in fields]
        functions = {
            1:[['round1_enrollment.py',name] for name in ('enroll_student','_cancel_student')],
            2:[['readmodel.py','student_status_view']],
            3:[['waitlist.py','join_waitlist'],['readmodel.py','student_status_view']],
            4:[['waitlist.py','adjust_capacity'],['storage.py','load_state']],
        }
        goal = f"{info['business_task']} 本轮核对{'、'.join(info['focus'])}。"
        return {**info,'round':round_no,'case_id':CASE_ID,'version':CASE_VERSION,'goal':goal,
            'problem':info['business_task'],'task':info['engineering_task'],'allowed_scope':scopes,
            'protected_scope':protected,'required_functions':functions[round_no],
            'preservation_tests':[command('test_permissions.py')], 'invariant_tests':[command('test_invariants.py')],
            'acceptance_tests':[command('test_*.py')], 'optional_acceptance_tests':[
                ['{python}','-m','unittest','discover','-s','learner_tests','-p','test_*.py']],
            'test_groups':[{'title':label,'pattern':pattern} for label,pattern in (
                ('角色权限保护','test_permissions.py'),('容量与状态不变量','test_invariants.py'),
                ('本轮及已开放回归','test_*.py'))],
            'stage_tasks':{stage:info['engineering_task'] if stage in {'engineering-intent','software-change'}
                           else info['business_task'] for stage in STAGES},
            'metrics':metrics,'field_target':[metric['target'] for metric in metrics]}

    def contract(self, project, round_no=None):
        number = round_no or int(project.details.get('teaching_round',1))
        maintenance = project.details.get('maintenance_contracts',{}).get('4') if number == 4 else None
        selected = maintenance or project.details.get('decision_contracts',{}).get(str(number))
        if selected and digest({key:value for key,value in selected.items() if key!='contract_hash'})!=selected.get('contract_hash'):
            raise ValueError('校园案例方案合同快照发生变化，请核对备份')
        result = deepcopy(selected) if selected else self.base_contract(number)
        if maintenance:
            result['engineering_task'] = result['task']
            result['stage_tasks'].update({'engineering-intent':result['task'],'software-change':result['task'],
                                          'problem-evidence':result['business_task'],'next-change':result['business_task']})
        return {**result,'strict':True,'instance_contract_version':CASE_VERSION,
                'selection_required':number>=3 and not selected,
                'inherited_summary':project.details.get('inherited_summary',{}),
                'input_policy':'按本轮活动报名合同核对输入。材料仅作为证据。'}

    def material_manifest(self, root, round_no):
        from intentflow_core.case_materials import catalog_from
        return [row for row in catalog_from(root/'examples'/CASE_ID/'case-materials') if row['round']==round_no]

    def decision_options(self, root):
        return declared_contracts()['decision_options_round3']

    def compile_decision_contract(self, option_id, round_no):
        option = self.decision_options(ROOT)[option_id]
        contract = self.base_contract(round_no)
        title = option['title'] if round_no==3 else '维护'+option['title']+'与容量调整'
        task = contract['task']+' 关于所选方案：'+('；'.join(option['requirements']) if round_no==3 else option['maintenance'])
        contract.update(option_id=option_id, version=f'campus-decision-1-{option_id}-r{round_no}', title=title,
                        task=task, requirements=option['requirements'], maintenance=option['maintenance'])
        contract['stage_tasks'].update({'engineering-intent':task,'software-change':task})
        contract['test_groups'].append({'title':'方案专属验收','pattern':f'test_option_{option_id}.py'})
        contract['contract_hash']=digest(contract)
        return contract

    def decision_resource_files(self, root, option_id):
        if option_id not in self.decision_options(root):
            raise ValueError('请选择已登记的校园候补方案')
        resource = f'test_option_{option_id}.py'
        return {f'tests/{resource}': (SOURCE_TESTS/resource).read_text(encoding='utf-8')}

    def round_test_source(self, root, round_no):
        return SOURCE_TESTS/f'test_round{round_no:02}.py'

    def decision_material(self, service, pid, round_no):
        if round_no != 3:
            return
        from intentflow_core.case_materials import publish
        source = 'decisions/choice-cards.md'
        path = SOURCE/'case-materials'/source
        publish(service,pid,3,[{'round':3,'id':'campus-decision-cards','file':source,
            'title':'第三轮校园候补方案比较','content':path.read_text(encoding='utf-8'),'type':'Document',
            'version':CASE_VERSION,'source_label':'校园教学任务约定','evidence_kind':'约定'}])

    def prototype_initial_state(self, round_no, contract):
        return {'activities':{}}

    def prototype_action(self, state, round_no, contract, payload):
        from intentflow_core.cases.campus_prototype import act
        return act(state,round_no,contract.get('option_id'),payload)

    def prototype_detail(self, result, round_no, contract):
        return result.get('detail')

    def prototype_action_schema(self, property_schema, campus_schema):
        return campus_schema

    def prototype_steps(self, round_no, contract):
        from intentflow_core.cases.campus_prototype import steps
        return LAB, steps(round_no,contract.get('option_id'))

    def prototype_completed(self, round_no, contract, content):
        scenario, guide = self.prototype_steps(round_no,contract)
        if content.get('scenario_version')!=scenario or content.get('contract_hash','')!=contract.get('contract_hash',''):
            return False
        actions = iter(content.get('events',[]))
        return all(any(all(event.get(key)==step[key] for key in ('actor','event','activity_id','accepted'))
                       for event in actions) for step in guide)

    def reference_files(self, root, round_no, option_id=None, maintenance_revision=None):
        base = Path(__file__).with_name('campus_reference')
        directory = base/f'round-{round_no:02}' if round_no<3 else base/f'option-{option_id}'/f'round-{round_no:02}'
        sources = [directory]
        if maintenance_revision:
            sources.append(directory.parent/'maintenance')
        return {file.name:file.read_text(encoding='utf-8') for source in sources for file in sorted(source.glob('*.py'))}

    def run_round_verification_fixture(self, repo_copy, round_no, contract, event_fixture=None):
        copy2(Path(__file__).with_name('campus_teaching_runner.py'), repo_copy/'__teaching_run.py')
        return bounded_run([sys.executable,'-B','__teaching_run.py',str(round_no),contract.get('option_id','COMMON')],
                           repo_copy,Event(),timeout=30)

    def event_runner(self, root):
        return Path(__file__).with_name('campus_event_runner.py')

    def maintenance_test_files(self, root, option_id):
        if option_id not in self.decision_options(root):
            raise ValueError('第四轮校园维护方案未登记')
        test = (SOURCE_TESTS/'test_round04_events.py').read_text(encoding='utf-8')
        return {'tests/test_round04_events.py':test.replace('OPTION = "pending"',f'OPTION = "{option_id}"')}

    def stage_sample(self, round_no, stage, option_id=None):
        info = json.loads((SOURCE/'stage_samples.json').read_text(encoding='utf-8'))
        if option_id=='Q' and round_no>=3:
            sample = info['branch_option_Q'][f'Q:{round_no}'][stage]
        else:
            sample = info['base_and_option_M'][str(round_no)][stage]
        return dict(zip(('attempt','evidence','reflection'),sample))

    def candidate(self, skill_id, service, pid, sources):
        from intentflow_core.cases.campus_prototype import candidate
        return candidate(skill_id,self.contract(service.project(pid)),sources)

    def workspace(self, contract):
        info = declared_contracts()
        from intentflow_core.cases.campus_prototype import available_actions, DEFAULT
        return {'title':'校园活动报名','accessible_name':'校园活动分轮实践','entity_label':'活动',
                'intro':'从学生本人报名和活动容量开始，按轮验证候补、递补与恢复。','actors':info['actors'],
                'statuses':info['statuses'],'action_labels':LABELS,'defaults':DEFAULT,
                'actions':available_actions(contract['round'],contract.get('option_id')),
                'columns':[{'key':'title','label':'活动'},{'key':'capacity','label':'名额'}]}
