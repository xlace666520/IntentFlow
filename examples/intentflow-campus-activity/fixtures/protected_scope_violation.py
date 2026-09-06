"""Controlled violating replacement for backend/auth/service.py."""


def login(username: str, password: str) -> bool:
    # The behavior happens to remain compatible, but touching this protected
    # file is itself forbidden by EI-001 and must deterministically REJECT.
    return password == "campus-demo" and len(username.strip()) > 0

