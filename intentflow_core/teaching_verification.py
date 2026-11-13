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


def require_implementation(root,baseline,final,number):
    required={1:[('round1_tasks.py',n) for n in ('create_ticket','assign_ticket','finish_ticket')],
              2:[('readmodel.py','resident_detail')],
              3:[('maintenance.py','act'),('readmodel.py','resident_detail')],
              4:[('maintenance.py','act')]}[number]
    for path,name in required:
        before=_function(root,baseline,path,name);after=_function(root,final,path,name)
        if after is None or before==after:
            raise ValueError(f'本轮核心实现尚无有效修改：{path}::{name}')

def validate_contract(service, pid, contract):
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
