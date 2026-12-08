"""A confirmed contract cannot silently omit the released teaching tests."""
import ast
from copy import deepcopy
from fnmatch import fnmatch
from pathlib import PurePosixPath
from adapters.git import git

LEARNER_COMMAND = ['{python}','-m','unittest','discover','-s','learner_tests','-p','test_*.py']


def execution_contract(contract, root, final):
    result=deepcopy(contract)
    names=git(root,'ls-tree','-r','--name-only',final).splitlines()
    added=any(n.startswith('learner_tests/') and fnmatch(PurePosixPath(n).name,'test_*.py') for n in names)
    if added and LEARNER_COMMAND not in result['acceptance_tests']:
        result['acceptance_tests'].append(LEARNER_COMMAND)
    result['learning_tests']='included' if LEARNER_COMMAND in result['acceptance_tests'] else 'not_added'
    return result


def _function(root,ref,path,name):
    try:
        tree=ast.parse(git(root,'show',f'{ref}:{path}'))
    except (ValueError,SyntaxError):
        return None
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name==name:
            if node.body and isinstance(node.body[0],ast.Expr) and isinstance(node.body[0].value,ast.Constant) and isinstance(node.body[0].value.value,str):
                node.body.pop(0)
            return ast.dump(node,include_attributes=False)
    return None


def require_implementation(root,baseline,final,number,contract=None):
    required={1:[('round1_tasks.py',n) for n in ('create_ticket','assign_ticket','finish_ticket')],
              2:[('readmodel.py','resident_detail')],
              3:[('maintenance.py','act'),('readmodel.py','resident_detail')],
              4:[('maintenance.py','act')]}[number]
    if contract and contract.get('required_functions'):required=contract['required_functions']
    for path,name in required:
        before=_function(root,baseline,path,name);after=_function(root,final,path,name)
        if after is None or before==after:
            raise ValueError(f'本轮核心实现尚无有效修改：{path}::{name}')

def validate_contract(service, pid, contract):
    from intentflow_core.case_contracts import candidate_errors,for_project
    current=for_project(service.project(pid))
    if current.get('option_id'):
        errors=candidate_errors('intent-design',contract,current)
        if errors:raise ValueError('；'.join(e['message'] for e in errors))
        import hashlib
        project=service.project(pid)
        resources = (project.details.get('maintenance_resource_hashes')
                     if project.details.get('teaching_round') == 4 else None)
        for name,expected in (resources or project.details.get('decision_resources',{})).items():
            actual=hashlib.sha256(git(project.repository,'show',f'HEAD:{name}').encode('utf-8')).hexdigest()
            if actual!=expected:raise ValueError('已选方案的受信验收资源发生变化：'+name)
    required = {
        "preservation_tests": "test_permissions.py",
        "invariant_tests": "test_invariants.py",
        "acceptance_tests": "test_*.py",
    }
    for key, pattern in required.items():
        command = ["{python}", "-m", "unittest", "discover", "-s", "tests", "-p", pattern]
        if command not in contract.get(key, []):
            raise ValueError("本轮设计必须保留实际验收命令：" + " ".join(command))
    for protected in ["tests/**", "run_demo.py", "README.md", ".gitignore"]:
        if protected not in contract.get("protected_scope", []):
            raise ValueError("本轮设计缺少必要保护范围：" + protected)
