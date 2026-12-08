"""Validated teaching material catalog; content is evidence, never instructions."""
import hashlib
import json
from pathlib import Path
from sqlalchemy import select
from intentflow_core.models import Artifact


def catalog(root):
    return catalog_from(Path(root)/'examples/property-management/case-materials')


def catalog_from(base, declared=None):
    if declared is not None and 'case-materials/catalog.json' not in declared:
        raise ValueError('案例包未登记材料目录')
    rows=json.loads((base/'catalog.json').read_text(encoding='utf-8'))
    if not isinstance(rows, list):
        raise ValueError('材料目录必须为条目列表')
    seen=set()
    for row in rows:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key].strip()
            for key in ('file','title','type','version','source_label','evidence_kind')):
            raise ValueError('材料缺少路径、标题、版本、性质或来源')
        number=row.get('round'); name=row['file']
        if declared is not None and ('case-materials/'+name not in declared or not isinstance(row.get('id'),str)):
            raise ValueError('材料目录引用了未登记的资源或缺少材料编号')
        path=(base/name).resolve()
        if type(number) is not int or number not in range(1,5) or not path.is_relative_to((base/f'round-{number:02}').resolve()):
            raise ValueError('材料路径与轮次不一致')
        key=row.get('id',name)
        if key in seen or not path.is_file():
            raise ValueError('材料重复或文件缺失：'+str(key))
        seen.add(key)
        if not row.get('version') or not row.get('source_label') or not row.get('evidence_kind'):
            raise ValueError('材料缺少版本、性质或来源：'+str(key))
        row={**row,'content':path.read_text(encoding='utf-8')}
        yield row


def load(service,pid,number):
    project = service.project(pid)
    bound = project.details.get('case_round_bindings', {}).get(str(number), {})
    if bound.get('source') == 'imported':
        load_bound_materials(service, pid, number, bound)
        return
    from intentflow_core.case_adapter import for_case
    adapter = for_case(project)
    rows = adapter.material_manifest(service.root, number) if adapter else catalog(service.root)
    publish(service, pid, number, rows)


def load_bound_materials(service, pid, number, bound):
    from intentflow_core.case_packages import CasePackageStore
    package, directory = CasePackageStore(service.data_root).find(bound['case_id'], bound['case_version'])
    if package.validation_hash != bound['validation_hash']:
        raise ValueError('项目已绑定的案例包资源发生变化')
    rows = catalog_from(directory/'case-materials', bound['resource_hashes'])
    publish(service, pid, number, rows, bound['validation_hash'])


def publish(service, pid, number, rows, package_hash=''):
    for row in rows:
        if row['round']!=number:
            continue
        candidates = select(Artifact.id).where(Artifact.project_id==pid,Artifact.kind=='Evidence',
            Artifact.data['material_id'].as_string()==row['id'], Artifact.data['teaching_round'].as_integer()==number)
        if package_hash:
            candidates = candidates.where(Artifact.data['case_package_hash'].as_string()==package_hash)
        exists=service.s.scalar(candidates)
        if exists:
            continue
        content=row['content']
        service.put(pid,'Evidence',row['title'],{
            'type':row['type'],'content':content,'origin':'case-materials/'+row['file'],
            'material_id':row['id'],'material_version':row['version'],'source_label':row['source_label'],
            'evidence_kind':row['evidence_kind'],'teaching_round':number,
            **({'case_package_hash':package_hash} if package_hash else {}),
            'material_hash':hashlib.sha256(content.encode('utf-8')).hexdigest(),
            'line_count':len(content.splitlines()),
        })


def reference(artifact):
    data=artifact.data;content=str(data.get('content',''))
    return {'id':artifact.id,'material_id':data.get('material_id',artifact.id),'title':artifact.title,
            'version':data.get('material_version','unversioned'),'round':data.get('teaching_round'),
            'hash':hashlib.sha256(content.encode('utf-8')).hexdigest(),'origin':data.get('origin',''),
            'evidence_kind':data.get('evidence_kind','人工证据'),'source_label':data.get('source_label','人工提供'),
            'line_count':len(content.splitlines()),'excerpt':content[:700]}
