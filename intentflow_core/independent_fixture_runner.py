"""Trusted business cross-checks against a fixed, bounded student-code snapshot."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def property_checks(scratch):
    from maintenance import MaintenanceSystem
    from readmodel import resident_detail
    from storage import load, save

    def scheduled(minute, at):
        system = MaintenanceSystem()
        ticket = system.act('resident-a', 'submit', title='锁芯损坏', location='1栋101', at=at)
        ticket_id = ticket['id']
        system.act('dispatcher', 'accept', ticket_id, at=at)
        system.act('dispatcher', 'assign', ticket_id, at=at)
        ticket = system.act('worker-a', 'set_contact', ticket_id, at=at, contact_at=minute)
        return system, ticket

    def visible(ticket):
        return resident_detail(ticket, 'resident-a')['contact_time']

    _, zero = scheduled(0, 0)
    zero_minute = visible(zero)
    assert type(zero_minute) is int and zero_minute == 0
    system, ticket = scheduled(660, 540)
    ticket_id = ticket['id']
    assert visible(ticket) == 660 and visible(ticket) < 820
    system.act('worker-a', 'start', ticket_id, at=620)
    system.act('worker-a', 'complete', ticket_id, at=630, result='更换锁芯')
    reopened = system.act('resident-a', 'reopen', ticket_id, at=640, result='需要返修')
    assert visible(reopened) is None
    rescheduled = system.act('worker-a', 'set_contact', ticket_id, at=650, contact_at=720)
    assert visible(rescheduled) == 720
    assert system.act('dispatcher', 'view', ticket_id, at=820)['expected_contact'] == 720

    source = scratch / 'orders.json'
    save(source, system.state)
    restored = MaintenanceSystem(load(source))
    current = restored.act('resident-a', 'view', ticket_id, at=1000)
    assert type(current['expected_contact']) is int and current['expected_contact'] == 720
    for at in (719, 720, 721, 820, 1000):
        assert (visible(current) < at) == (visible(rescheduled) < at)


def campus_checks(option, scratch):
    from models import new_state, remaining_capacity
    from round1_enrollment import create_activity, enroll_student, cancel_enrollment
    from storage import load_state, save_state
    from waitlist import adjust_capacity, join_waitlist

    def scenario(enrolled, queue):
        state = new_state()
        create_activity(state, 'organizer-1', 'ACT-900', '教学讲座', len(enrolled))
        for student in enrolled:
            enroll_student(state, student, 'ACT-900', at=90)
        for index, student in enumerate(queue):
            join_waitlist(state, student, 'ACT-900', at=100 + index * 10)
        return state

    def activity(state):
        return state['activities']['ACT-900']

    def status(state, student):
        return activity(state)['enrollments'][student]['status']

    state = scenario(['student-a', 'student-b'], ['student-c'])
    adjust_capacity(state, 'organizer-1', 'ACT-900', 1, '场地调整', 180)
    assert status(state, 'student-a') == status(state, 'student-b') == 'enrolled'
    cancel_enrollment(state, 'student-a', 'ACT-900', at=200)
    assert remaining_capacity(activity(state)) == 0 and status(state, 'student-c') == 'waitlisted'
    cancel_enrollment(state, 'student-b', 'ACT-900', at=210)
    expected = 'enrolled' if option == 'Q' else 'pending_confirm'
    assert remaining_capacity(activity(state)) == 0 and status(state, 'student-c') == expected

    queued = scenario(['student-b'], ['student-c', 'student-a'])
    source = scratch / 'enrollments.json'
    save_state(queued, source)
    restored = load_state(source)
    assert restored == queued
    cancel_enrollment(restored, 'student-b', 'ACT-900', at=200)
    assert status(restored, 'student-c') == expected and status(restored, 'student-a') == 'waitlisted'
    if option == 'M':
        from waitlist import confirm_offer, expire_offers
        deadline = activity(restored)['enrollments']['student-c']['offer_deadline']
        assert not expire_offers(restored, 'organizer-1', 'ACT-900', at=deadline)
        at_deadline = deepcopy(restored)
        assert confirm_offer(at_deadline, 'student-c', 'ACT-900', at=deadline)['status'] == 'enrolled'
        expire_offers(restored, 'organizer-1', 'ACT-900', at=deadline + 1)
        assert status(restored, 'student-c') == 'declined' and status(restored, 'student-a') == 'pending_confirm'


if __name__ == '__main__':
    case_id, option, case_path = sys.argv[1:]
    sys.path.insert(0, case_path)
    with TemporaryDirectory(prefix='state-', dir=case_path) as scratch:
        if case_id == 'property-management':
            property_checks(Path(scratch))
        else:
            campus_checks(option, Path(scratch))
