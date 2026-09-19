"""Validate additive migration on a new SQLite copy, never on the source."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

from sqlalchemy import select
from intentflow_core.models import database, Project
from intentflow_core.versioning import Versioning


def snapshot(path):
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        result = {}
        for table in ("projects", "artifacts", "skill_runs", "ai_suggestions"):
            if table in tables:
                columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
                rows = sorted(db.execute(f"SELECT * FROM {table}").fetchall(), key=lambda r: str(r[0]))
                result[table] = {"columns": columns, "rows": rows}
        return result


def validate(source, destination):
    source, destination = Path(source).resolve(strict=True), Path(destination).resolve()
    if source == destination or destination.exists():
        raise ValueError("目标必须是尚不存在的新副本文件，不能覆盖源库或已有文件")
    destination.parent.mkdir(parents=True, exist_ok=True)
    before = snapshot(source)
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as original, sqlite3.connect(destination) as copy:
        original.backup(copy)
        if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("副本完整性校验失败，停止迁移")
    # The destination is a newly-created disposable copy. Explicitly authorize
    # migration there; the source stays open read-only and is verified again
    # below. Production startup must still require its separate opt-in flag.
    engine, factory = database("sqlite:///" + destination.as_posix(), allow_migration=True)
    try:
        with factory.begin() as s:
            for pid in s.scalars(select(Project.id)):
                Versioning(s).ensure(pid)
    finally:
        engine.dispose()
    after = snapshot(destination)
    for table, value in before.items():
        positions = [after[table]["columns"].index(c) for c in value["columns"]]
        preserved = [tuple(row[i] for i in positions) for row in after[table]["rows"]]
        if preserved != value["rows"]:
            raise ValueError("迁移改变了原始记录：" + table)
    # Re-read the source to verify that this tool never modified it.
    if snapshot(source) != before:
        raise ValueError("验证期间源库发生变化；请停止服务后重新制作副本，不判为验证通过")
    return {"status": "PASS", "source_unchanged": True,
            "preserved_rows": {t: len(v["rows"]) for t, v in before.items()},
            "source_fingerprint": hashlib.sha256(json.dumps(before, default=str, sort_keys=True).encode()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--destination", required=True)
    args = parser.parse_args()
    print(json.dumps(validate(args.source, args.destination), ensure_ascii=False, indent=2))
