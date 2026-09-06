"""Deliberately simple protected behavior for the demo."""


def login(username: str, password: str) -> bool:
    return bool(username.strip()) and password == "campus-demo"

