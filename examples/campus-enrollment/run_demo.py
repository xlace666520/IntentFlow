"""Execute the round 1 public interfaces against a disposable state."""

import json
import tempfile
from pathlib import Path

from models import new_state
from round1_enrollment import cancel_enrollment, create_activity, enroll_student
from storage import load_state, save_state


def run():
    state = new_state()
    activity = create_activity(state, "organizer-1", "club-day", "社团开放日", 1)
    activity_id = activity["id"]
    trace = [enroll_student(state, "student-a", activity_id, at=1)]
    try:
        enroll_student(state, "student-b", activity_id, at=2)
    except ValueError as exc:
        trace.append({"student": "student-b", "rejected": True, "reason": str(exc)})
    else:
        raise AssertionError("活动满额时第二次报名应被拒绝")
    trace.append(cancel_enrollment(state, "student-a", activity_id, "有课", at=3))
    trace.append(enroll_student(state, "student-b", activity_id, at=4))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "campus.json"
        save_state(state, path)
        if load_state(path) != state:
            raise AssertionError("保存后读回的报名状态不一致")
    return {"trace": trace, "state": state, "persistence_ok": True}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False))
