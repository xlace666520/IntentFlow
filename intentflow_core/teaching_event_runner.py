"""Trusted scenario driver. Run against the isolated copied code, with an explicit clock."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random
import sys


def simulate(case, spec):
    sys.path.insert(0, str(case))
    from maintenance import MaintenanceSystem
    from readmodel import resident_detail
    from storage import load, save

    logical_time = spec['logical_time']
    seed = random.Random(spec['seed'])
    system = MaintenanceSystem()
    repair_reason = f'返修记录 {seed.randrange(100, 1000)}'
    ticket = system.act('resident-a', 'submit', at=0, title='门锁损坏', location='2栋101')
    tid = ticket['id']
    system.act('dispatcher', 'accept', tid, at=1)
    system.act('dispatcher', 'assign', tid, at=2)
    checks = {}
    restore_result = None
    corrupt_preserved = None

    def act(actor, operation, at, **values):
        return system.act(actor, operation, tid, at=at, **values)

    def rejects(callback):
        before = deepcopy(system.state)
        try:
            callback()
        except ValueError:
            return system.state == before
        return False

    def assigned_contact(at, value):
        return act('worker-a', 'set_contact', at, contact_at=value)

    def repair(at):
        act('worker-a', 'start', at)
        act('worker-a', 'complete', at + 1, result='更换锁芯')
        return act('resident-a', 'reopen', at + 2, result=repair_reason)

    def roundtrip():
        target = case / 'event-state.json'
        save(target, system.state)
        return load(target)

    fixture = spec['fixture_id']
    if fixture == 'fixture_a_service_window_transition':
        assigned_contact(100, 350)
        checks['chk_a_legacy_schedule_preserved_before_cutoff'] = resident_detail(system.state['tickets'][0], 'resident-a')['contact_time'] == 350
        checks['chk_a_new_schedule_enforces_480_to_1260_window'] = rejects(lambda: assigned_contact(logical_time, 1261))
        permitted = rejects(lambda: act('worker-b','set_contact',logical_time,contact_at=1260))
        cannot_cancel = rejects(lambda: act('resident-a','cancel',logical_time))
        repaired = repair(logical_time)
        checks['chk_a_owner_permission_and_cancel_reopen_intact'] = permitted and cannot_cancel and repaired['status'] == 'processing'
    elif fixture == 'fixture_a_stale_contact_after_reopen':
        assigned_contact(logical_time - 40, logical_time + 30)
        repaired = repair(logical_time)
        checks['chk_a_reopen_clears_active_expected_contact'] = (repaired.get('expected_contact') is None
            and resident_detail(repaired, 'resident-a')['contact_time'] is None)
        restored = roundtrip()
        restore_result = {'restored_from_snapshot': restored == system.state}
        checks['chk_a_repair_history_preserved_after_reload'] = restored == system.state and any(
            entry.get('reason') == repair_reason for entry in restored['tickets'][0]['history'])
        damaged = case / 'event-damaged.json'
        damaged.write_bytes(b'{"tickets": [')
        original_hash = sha256(damaged.read_bytes()).hexdigest()
        corrupted_load = rejects(lambda: load(damaged))
        corrupted_save = rejects(lambda: save(damaged, system.state))
        final_hash = sha256(damaged.read_bytes()).hexdigest()
        corrupt_preserved = original_hash == final_hash
        restore_result.update(damaged_original_sha256=original_hash, damaged_after_sha256=final_hash)
        checks['chk_a_corrupt_storage_file_preserved'] = corrupted_load and corrupted_save and corrupt_preserved
    elif fixture == 'fixture_b_reason_category_and_legacy_history':
        assigned_contact(100, 120)
        ticket = act('worker-a','reschedule',110,contact_at=180,result='零件尚未到齐',category='parts_preparation')
        checks['chk_b_new_reschedule_validates_controlled_category'] = ticket['contact_history'][-1].get('category') == 'parts_preparation'
        checks['chk_b_rejected_category_leaves_history_untouched'] = rejects(lambda:act('worker-a','reschedule',115,
            contact_at=190,result='临时说明',category='unknown'))
        legacy = deepcopy(system.state)
        legacy['tickets'][0]['contact_history'][0].pop('category',None)
        target = case / 'event-legacy.json'
        save(target,legacy)
        old = resident_detail(load(target)['tickets'][0],'resident-a')['contact_history'][0]
        checks['chk_b_legacy_free_text_history_loads_as_legacy_unclassified'] = old['category'] == 'legacy_unclassified' and old['reason'] == '零件尚未到齐'
    elif fixture == 'fixture_b_missing_reschedule_entry_on_reload':
        assigned_contact(100,120)
        revised = bool(spec.get('maintenance_revision'))
        for at, value, reason in ((110,180,'更改联系安排'),(115,200,'重新核对')):
            kwargs = {'category':'resident_time_change'} if revised else {}
            act('worker-a','reschedule',at,contact_at=value,result=reason,**kwargs)
        repaired = repair(logical_time)
        modified = repaired.get('contact_history', [])
        checks['chk_b_full_chronological_contact_history_retained_across_reopen'] = [row['new_time'] for row in modified] == [180,200]
        checks['chk_b_repair_history_and_contact_history_strictly_separated'] = all('event' not in row for row in modified) and any(
            row['event'] == 'reopen' for row in repaired['history'])
        restored = roundtrip()
        checks['chk_b_reload_roundtrip_preserves_all_entries'] = restored == system.state
        restore_result = {'restored_from_snapshot': restored == system.state}
    elif fixture == 'fixture_c_grace_period_contract_switch':
        assigned_contact(540, 600)
        revised = bool(spec.get('maintenance_revision'))
        boundary = 615 if revised else 600
        checks['chk_c_grace_15_excludes_boundary_and_includes_strictly_exceeded'] = not system.overdue('dispatcher',at=boundary) and bool(system.overdue('dispatcher',at=boundary+1))
        strict = {'grace_minutes':0} if revised else {}
        checks['chk_c_explicit_zero_grace_matches_legacy_strict_rule'] = not system.overdue('dispatcher',at=600,**strict) and bool(system.overdue('dispatcher',at=601,**strict))
        before = deepcopy(system.state)
        selected = system.overdue('dispatcher',at=boundary+1)
        if selected:
            selected[0]['status'] = 'invalid'
        checks['chk_c_readonly_dispatcher_permission_and_defensive_copy'] = bool(selected) and system.state == before and rejects(
            lambda: system.overdue('resident-a',at=boundary+1))
    elif fixture == 'fixture_c_terminal_and_reopened_leak_in_overdue':
        assigned_contact(540,600)
        act('worker-a','start',logical_time-5)
        act('worker-a','complete',logical_time-4,result='处理完成')
        completed_valid = not system.overdue('dispatcher',at=logical_time)
        act('resident-a','reopen',logical_time-3,result=repair_reason)
        reopened_valid = not system.overdue('dispatcher',at=logical_time)
        act('worker-a','complete',logical_time-2,result='修复完成')
        act('resident-a','close',logical_time-1)
        cancelled = system.act('resident-a','submit',at=logical_time-2,title='重复报修',location='2栋101')
        system.act('resident-a','cancel',cancelled['id'],at=logical_time-1)
        checks['chk_c_completed_closed_cancelled_excluded_immediately'] = completed_valid and not system.overdue('dispatcher',at=logical_time)
        legacy = deepcopy(system.state)
        legacy['tickets'][0].update(status='assigned')
        legacy['tickets'][0].pop('expected_contact',None)
        checks['chk_c_reopened_unscheduled_and_legacy_missing_excluded'] = reopened_valid and not MaintenanceSystem(legacy).overdue('dispatcher',at=logical_time)
        before = system.overdue('dispatcher',at=logical_time)
        restored = roundtrip()
        checks['chk_c_reload_recompute_at_same_logical_time_identical'] = MaintenanceSystem(restored).overdue('dispatcher',at=logical_time) == before
        restore_result = {'restored_from_snapshot': restored == system.state}
    else:
        raise ValueError('未登记的维护事件运行夹具')
    return {'state':system.state, 'checks':checks, 'corrupt_file_preserved':corrupt_preserved, 'restore_result':restore_result}


if __name__ == '__main__':
    case_dir = Path(sys.argv[1]).resolve()
    specification = json.loads(sys.argv[2])
    print(json.dumps(simulate(case_dir, specification), ensure_ascii=False, sort_keys=True, allow_nan=False))
