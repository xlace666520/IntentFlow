"""Save and load the enrollment case as local JSON."""

import json
from pathlib import Path


def save_state(state, path):
    Path(path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def load_state(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
