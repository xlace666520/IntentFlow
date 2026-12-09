"""Registered, evidence-bound checks for the campus teaching case."""
from functools import lru_cache
import hashlib

from intentflow_core.case_materials import catalog_from
from intentflow_core.versioning import digest


SCHEMA = 'campus-topics-1'
RUBRIC = 'campus-evidence-rules-1'
TOPICS = {
    'CAMPUS_CAPACITY': (1, '满额时拒绝新增报名', 'rejects_when_full'),
    'CAMPUS_OWN_VIEW': (2, '只允许查看本人报名', 'requires_own_view'),
    'CAMPUS_WAITLIST': (3, '满额候补按已选方案流转', 'uses_selected_policy'),
    'CAMPUS_SHRINK': (4, '缩容保留已录取学生', 'retains_enrolled_on_shrink'),
}
RULE_HASH = digest({'schema':SCHEMA,'rubric':RUBRIC,'topics':TOPICS})


def topic_data():
    return {key:{'topic_id':key,'title':title,'applicable_rounds':[number],
                 'predicates':[{'predicate_id':predicate,'type':'bool','label':title}]}
            for key,(number,title,predicate) in TOPICS.items()}


@lru_cache(maxsize=4)
def trusted(root):
    rows = catalog_from(root/'examples/campus-enrollment/case-materials')
    return {row['id']:(row['version'],'case-materials/'+row['file'],
                       hashlib.sha256(row['content'].encode()).hexdigest()) for row in rows}


def evaluate(root, claim, citations):
    number, title, predicate = TOPICS[claim['topic_id']]
    source = f'campus-round-{number:02}-03-rules'
    registered = trusted(root)[source]
    direct = []
    limits = []
    for ref in citations:
        if (ref['claim_id']!=claim['claim_id'] or ref['source_type']!='material' or ref.get('material_id')!=source
                or (ref.get('source_version'),ref.get('origin'),ref.get('lf_sha256'))!=registered):
            continue
        if ref['relation']=='SUPPORTS' and ref['line_from']<=6<=ref['line_to']:
            direct.append(ref['citation_id'])
        if ref['relation']=='LIMITS' and ref['line_from']<=8<=ref['line_to']:
            limits.append(ref['citation_id'])
    condition = next((value for value in claim['conditions'] if value['predicate_id']==predicate
                      and set(direct).intersection(value['citation_ids'])),None)
    if condition and condition['value'] is False:
        verdict, gap = 'CONFLICTED', '登记的条件与校园案例约定冲突。'
    elif condition and limits:
        verdict, gap = 'SUPPORTED', '登记的条件与本轮材料相符，执行结果仍需核对。'
    else:
        verdict, gap = 'INSUFFICIENT', '还需用本轮业务条款支持条件，并单独引用材料的证据边界。'
    return {'claim_id':claim['claim_id'],'topic_id':claim['topic_id'],'verdict':verdict,
            'criterion_id':claim['topic_id']+'_'+verdict,'source_refs':sorted(set(direct+limits)),
            'gap':gap,'next_action':'按固定提交的可观察结果核对：'+title+'。'}
