"""Compare immutable learning revisions and their original rule feedback."""
from intentflow_core.evidence_feedback import feedback_history, read_submission


def changes(left, right, key):
    old = {item[key]: item for item in left}
    new = {item[key]: item for item in right}
    return [{'id': identity, 'left': old.get(identity), 'right': new.get(identity)}
            for identity in sorted(old.keys() | new.keys()) if old.get(identity) != new.get(identity)]


def immutable_commit_refs(content):
    return sorted({ref['code_commit'] for ref in content['citations'] if ref['source_type'] == 'execution'})


def compare_records(left, right):
    old, new = left['content'], right['content']
    if old['basis']['round_no'] != new['basis']['round_no'] or old['stage'] != new['stage']:
        raise ValueError('仅可对照同一轮次和阶段的学习提交')
    old_feedback = (left.get('feedback') or {}).get('content', {})
    new_feedback = (right.get('feedback') or {}).get('content', {})
    basis_diff = {key: {'left': value, 'right': new['basis'].get(key)}
                  for key, value in old['basis'].items() if value != new['basis'].get(key)}
    old_commits, new_commits = immutable_commit_refs(old), immutable_commit_refs(new)
    if old_commits != new_commits:
        basis_diff['code_commits'] = {'left': old_commits, 'right': new_commits}
    reasons = [key for key in ('case_version', 'contract_hash') if key in basis_diff]
    for key in ('rubric_version', 'ruleset_hash'):
        if not old_feedback.get(key) or old_feedback.get(key) != new_feedback.get(key):
            reasons.append(key)
    old_citations = [{key: value for key, value in ref.items() if key != 'reason'} for ref in old['citations']]
    new_citations = [{key: value for key, value in ref.items() if key != 'reason'} for ref in new['citations']]
    old_reasons = [{'citation_id': ref['citation_id'], 'reason': ref['reason']} for ref in old['citations']]
    new_reasons = [{'citation_id': ref['citation_id'], 'reason': ref['reason']} for ref in new['citations']]
    verdicts = None
    if not reasons:
        verdicts = changes(
            [{key: item[key] for key in ('claim_id', 'verdict')} for item in old_feedback['items']],
            [{key: item[key] for key in ('claim_id', 'verdict')} for item in new_feedback['items']], 'claim_id')
    return {'left_id': left['id'], 'right_id': right['id'], 'basis_diff': basis_diff, 'comparable': not reasons,
            'incomparable_reasons': reasons, 'changed_claims': changes(old['claims'], new['claims'], 'claim_id'),
            'changed_citations': changes(old_citations, new_citations, 'citation_id'),
            'changed_reasons': changes(old_reasons, new_reasons, 'citation_id'), 'changed_verdicts': verdicts,
            'left_feedback': left.get('feedback'), 'right_feedback': right.get('feedback')}


def comparison(service, pid, left_id, right_id):
    left, right = (read_submission(service, pid, identity) for identity in (left_id, right_id))
    for record in (left, right):
        attempts = feedback_history(service, pid, record['id'], 0, 1)['items']
        record['feedback'] = attempts[0] if attempts else None
    return compare_records(left, right)
