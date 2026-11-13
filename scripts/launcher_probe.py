"""Read-only startup probes; the separate repair operation is explicitly invoked."""
from pathlib import Path
import argparse
import importlib
import importlib.util
import json
import os
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
DATA = ROOT / ".intentflow-data"
LOGS = None


def validate_data_paths():
    from intentflow_core.startup import configuration
    configuration(ROOT, DATA, LOGS)


def environment():
    config_path = ROOT / ".venv" / "pyvenv.cfg"
    config = dict(line.split("=", 1) for line in config_path.read_text().splitlines() if "=" in line)
    config = {key.strip(): value.strip() for key, value in config.items()}
    if sys.version_info < (3, 11):
        raise RuntimeError("Python 3.11+ required")
    if Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        raise RuntimeError("Interpreter is not this project's independent .venv")
    if config.get("version", "").split(".")[:2] != [str(v) for v in sys.version_info[:2]]:
        raise RuntimeError("pyvenv.cfg version differs from the running interpreter")
    if not Path(sys.base_prefix).is_dir() or not Path(sys._base_executable).is_file():
        raise RuntimeError("Base Python executable was moved or removed")
    if not importlib.util.find_spec("pip"):
        raise RuntimeError("pip is missing from this environment")
    return {"version": sys.version.split()[0], "base": sys._base_executable, "executable": sys.executable}


def dependencies():
    # Import native extensions as well as the complete lazy API module. Do not
    # initialize the app, create a database or write bytecode during inspection.
    for module in ("fastapi", "uvicorn", "sqlalchemy", "pydantic", "jsonschema",
                   "yaml", "httpx", "psycopg", "pytest"):
        importlib.import_module(module)
    return {"dependencies": "imports OK"}


def application():
    importlib.import_module("apps.api.main")
    return {"api_import": "OK (not a server health check)"}


def schema():
    validate_data_paths()
    from intentflow_core.models import inspect_sqlite_database
    return inspect_sqlite_database(DATA / 'intentflow.db')


def prepare_database(allow_migration=False):
    status = schema()
    if status['state'] == 'unsupported':
        raise RuntimeError(status['reason'] + '; no migration was attempted')
    if status['state'] == 'migration_required' and not allow_migration:
        raise RuntimeError('Database migration required; add -AllowDatabaseMigration (no database changes made)')
    from intentflow_core.models import database
    DATA.mkdir(parents=True, exist_ok=True)
    engine, _ = database('sqlite:///' + (DATA / 'intentflow.db').as_posix(), allow_migration=allow_migration)
    engine.dispose()
    return {'database': 'ready', 'previous_state': status['state'], 'migration_authorized': allow_migration}


def paths():
    validate_data_paths()
    from intentflow_core.projects import rebase_repository_path
    db = DATA / "intentflow.db"
    counts = {"repair_candidates": 0, "unresolved": 0}
    if not db.is_file():
        return counts
    # Read-only SQLite mode never initializes a database or migrates its schema.
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as connection:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='projects'").fetchone():
            raise RuntimeError("Existing database has no projects table; schema migration is separate from path repair")
        for (stored,) in connection.execute("SELECT repository FROM projects"):
            if not stored or Path(stored).is_dir():
                continue
            candidate = rebase_repository_path(stored, DATA / "repositories")
            key = "repair_candidates" if candidate is not None and candidate.is_dir() else "unresolved"
            counts[key] += 1
    return counts


def repair_paths():
    validate_data_paths()
    # No external database URL, no database creation and no schema migration.
    if not (DATA / "intentflow.db").is_file():
        return {"repaired": 0}
    os.environ.pop("INTENTFLOW_DATABASE_URL", None)
    os.environ.pop("INTENTFLOW_ALLOW_DATABASE_MIGRATION", None)
    from intentflow_core.projects import repair_repository_paths_in_data_root
    repaired = repair_repository_paths_in_data_root(DATA, "sqlite:///" + (DATA / "intentflow.db").as_posix())
    return {"repaired": repaired, **paths()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('action')
    parser.add_argument('--data-directory')
    parser.add_argument('--log-directory')
    parser.add_argument('--port', type=int, default=8879)
    parser.add_argument('--allow-database-migration', action='store_true')
    args = parser.parse_args()
    try:
        from intentflow_core.startup import configuration, inspect_instance
        config = configuration(ROOT, args.data_directory, args.log_directory, args.port)
        DATA, LOGS = Path(config['data']), Path(config['logs'])
        def inspect_service():
            try:
                record = inspect_instance(config)
                return {'instance': 'verified' if record else 'not running'}
            except RuntimeError as error:
                return {'instance': 'unverified/conflict', 'detail': str(error)}
        action = {"environment": environment, "dependencies": dependencies,
                  "application": application, "schema": schema,
                  "config": lambda: config, "instance": inspect_service,
                  "database": lambda: prepare_database(args.allow_database_migration),
                  "paths": paths, "repair-paths": repair_paths}[args.action]
        print(json.dumps(action(), ensure_ascii=True))
    except Exception as error:
        print(f"{type(error).__name__}: {error}")
        sys.exit(1)
