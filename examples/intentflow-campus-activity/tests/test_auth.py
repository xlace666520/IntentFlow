from backend.auth.service import login


def test_login_behavior_is_preserved():
    assert login("student", "campus-demo") is True
    assert login("student", "wrong") is False

