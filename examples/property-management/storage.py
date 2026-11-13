"""教学用本地 JSON 保存；不宣称并发数据库或生产级持久化。"""
import json, os
from pathlib import Path

def save(path, state):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, target)

def load(path):
    target = Path(path)
    if not target.exists():
        return {"tickets": [], "next_number": 1}
    value = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("tickets"), list) or type(value.get("next_number")) is not int:
        raise ValueError("保存文件格式不正确；不能静默丢弃工单")
    return value
