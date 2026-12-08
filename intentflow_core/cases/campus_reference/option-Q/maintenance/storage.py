"""Durable local JSON snapshots and compatibility with early campus saves."""

import json
import tempfile
from pathlib import Path


def save_state(state, path):
    destination = Path(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent, delete=False) as stream:
        pending = Path(stream.name)
        try:
            json.dump(state, stream, ensure_ascii=False, indent=2)
            stream.close()
            pending.replace(destination)
        finally:
            stream.close()
            pending.unlink(missing_ok=True)


def load_state(path):
    try:
        state = json.loads(Path(path).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("报名存档不是有效的 JSON，已保留原文件") from error
    if not isinstance(state, dict) or not isinstance(state.get("activities"), dict):
        raise ValueError("报名存档缺少有效的活动数据")
    for activity in state["activities"].values():
        if not isinstance(activity, dict):
            raise ValueError("报名存档包含无效的活动数据")
        for field in ("waitlist", "promotion_log", "capacity_history"):
            activity.setdefault(field, [])
        for entry in activity["promotion_log"]:
            entry.setdefault("trigger", "legacy_promotion")
    return state
