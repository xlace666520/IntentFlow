from concurrent.futures import ThreadPoolExecutor

from backend.enrollment.service import Activity


def test_concurrent_registration_never_exceeds_capacity():
    activity = Activity(capacity=30)
    with ThreadPoolExecutor(max_workers=40) as pool:
        results = list(pool.map(activity.register, [f"student-{i}" for i in range(40)]))
    assert sum(results) == 30
    assert len(activity.registrations) == 30


def test_one_student_one_registration():
    activity = Activity(capacity=30)
    assert activity.register("student-1") is True
    assert activity.register("student-1") is False
    assert len(activity.registrations) == 1


def test_cancel_behavior_is_preserved():
    activity = Activity(capacity=30)
    activity.register("student-1")
    assert activity.cancel("student-1") is True
    assert activity.cancel("student-1") is False

