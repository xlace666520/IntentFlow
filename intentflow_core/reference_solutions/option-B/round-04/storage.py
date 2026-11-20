"""教学用本地 JSON 保存；不宣称并发数据库或生产级持久化。"""
import json, os, tempfile
from pathlib import Path

def _validate_state(value):
    if not isinstance(value, dict) or not isinstance(value.get("tickets"), list) or type(value.get("next_number")) is not int:
        raise ValueError("保存文件格式不正确；不能静默丢弃工单")
    return value


def save(path, state):
    content = json.dumps(_validate_state(state), ensure_ascii=False)
    target = Path(path)
    # A damaged file must be inspected or restored explicitly, never reset by save.
    if target.exists():
        load(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                         prefix=target.name + ".", suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(content)
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

def load(path):
    target = Path(path)
    if not target.exists():
        return {"tickets": [], "next_number": 1}
    try:
        value = json.loads(target.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("保存文件损坏，已保留原文件；请核对或从备份恢复") from exc
    return _validate_state(value)
