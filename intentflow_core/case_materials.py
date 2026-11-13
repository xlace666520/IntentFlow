"""Validated teaching material catalog; content is evidence, never instructions."""
import hashlib
import json
from pathlib import Path
from sqlalchemy import select
from intentflow_core.models import Artifact


def catalog(root):
    base=Path(root)/'examples/property-management/case-materials'
    rows=json.loads((base/'catalog.json').read_text(encoding='utf-8'))
    seen=set()
    for row in rows:
        number=row.get('round'); name=row.get('file','')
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
    for row in catalog(service.root):
        if row['round']!=number:
            continue
        exists=service.s.scalar(select(Artifact.id).where(Artifact.project_id==pid,Artifact.kind=='Evidence',Artifact.data['material_id'].as_string()==row['id']))
        if exists:
            continue
        content=row['content']
        service.put(pid,'Evidence',row['title'],{
            'type':row['type'],'content':content,'origin':'case-materials/'+row['file'],
            'material_id':row['id'],'material_version':row['version'],'source_label':row['source_label'],
            'evidence_kind':row['evidence_kind'],'teaching_round':number,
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
