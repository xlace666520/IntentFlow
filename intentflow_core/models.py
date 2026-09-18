"""SQLAlchemy persistence; immutable versioned objects and explicit provenance."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import JSON, String, Text, ForeignKey, Integer, UniqueConstraint, create_engine, inspect, text, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

def uid():
    return str(uuid.uuid4())

def now():
    return datetime.now(timezone.utc).isoformat()

class Base(DeclarativeBase):
    pass

class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    repository: Mapped[str] = mapped_column(Text, default="")
    source_type: Mapped[str] = mapped_column(String(30), default="blank")
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class LearningNote(Base):
    __tablename__ = "learning_notes"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    stage: Mapped[str] = mapped_column(String(50), primary_key=True)
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[str] = mapped_column(String(50), default=now)

class Artifact(Base):
    __tablename__ = "artifacts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(60), index=True)
    title: Mapped[str] = mapped_column(String(300))
    data: Mapped[dict] = mapped_column(JSON)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    actor: Mapped[str] = mapped_column(String(100), default="local-user")
    status: Mapped[str] = mapped_column(String(30), default="CONFIRMED")
    workflow_step: Mapped[str] = mapped_column(String(50), default="")
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class SkillRun(Base):
    __tablename__ = "skill_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    skill_id: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(30))
    mode: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    sources: Mapped[list] = mapped_column(JSON)
    inputs: Mapped[dict] = mapped_column(JSON)
    suggestion: Mapped[dict] = mapped_column(JSON, default=dict)
    result_ids: Mapped[list] = mapped_column(JSON, default=list)
    workflow_step: Mapped[str] = mapped_column(String(50), default="")
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class AISuggestion(Base):
    __tablename__ = "ai_suggestions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    workflow_step: Mapped[str] = mapped_column(String(50), index=True)
    skill_run_id: Mapped[str] = mapped_column(ForeignKey("skill_runs.id"), index=True)
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(200))
    input_snapshot_hash: Mapped[str] = mapped_column(String(64))
    output: Mapped[dict] = mapped_column(JSON)
    rationale: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="GENERATED")
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class EngineeringObject(Base):
    """Stable identity. Its approved content lives exclusively in revisions."""
    __tablename__ = "engineering_objects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(60))
    current_revision: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class Revision(Base):
    __tablename__ = "object_revisions"
    __table_args__ = (UniqueConstraint("object_id", "number"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    object_id: Mapped[str] = mapped_column(ForeignKey("engineering_objects.id"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    parent_id: Mapped[str] = mapped_column(String(36), default="")
    title: Mapped[str] = mapped_column(String(300))
    content: Mapped[dict] = mapped_column(JSON)
    content_hash: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(100), default="local-user")
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class Baseline(Base):
    __tablename__ = "requirement_baselines"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    parent_id: Mapped[str] = mapped_column(String(36), default="")
    title: Mapped[str] = mapped_column(String(300))
    members: Mapped[dict] = mapped_column(JSON, default=dict)
    code_commit: Mapped[str] = mapped_column(String(64), default="")
    actor: Mapped[str] = mapped_column(String(100), default="local-user")
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class Iteration(Base):
    __tablename__ = "work_iterations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    baseline_id: Mapped[str] = mapped_column(ForeignKey("requirement_baselines.id"))
    number: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class ProjectState(Base):
    __tablename__ = "project_version_state"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    baseline_id: Mapped[str] = mapped_column(ForeignKey("requirement_baselines.id"))
    iteration_id: Mapped[str] = mapped_column(ForeignKey("work_iterations.id"))
    generation: Mapped[int] = mapped_column(Integer, default=0)

class ArtifactScope(Base):
    __tablename__ = "artifact_iteration_scope"
    artifact_id: Mapped[str] = mapped_column(ForeignKey("artifacts.id"), primary_key=True)
    iteration_id: Mapped[str] = mapped_column(ForeignKey("work_iterations.id"), index=True)
    baseline_id: Mapped[str] = mapped_column(ForeignKey("requirement_baselines.id"))

class TypedRelation(Base):
    __tablename__ = "typed_relations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("engineering_objects.id"))
    target_id: Mapped[str] = mapped_column(ForeignKey("engineering_objects.id"))
    kind: Mapped[str] = mapped_column(String(30))
    baseline_id: Mapped[str] = mapped_column(ForeignKey("requirement_baselines.id"))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class EngineeringRun(Base):
    __tablename__ = "engineering_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    baseline_id: Mapped[str] = mapped_column(ForeignKey("requirement_baselines.id"))
    kind: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), default="QUEUED")
    inputs: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(50), default=now)
    finished_at: Mapped[str] = mapped_column(String(50), default="")

class EngineeringEvent(Base):
    __tablename__ = "engineering_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(50), default=now)

class EngineeringDraft(Base):
    __tablename__ = "engineering_drafts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    baseline_id: Mapped[str] = mapped_column(ForeignKey("requirement_baselines.id"))
    kind: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30), default="DRAFT")
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(50), default=now)

def _immutable(mapper, connection, target):
    raise ValueError("已确认修订、基线与历史事件不可覆盖或删除，请创建新修订")

for _record in (Revision, Baseline, Iteration, TypedRelation, EngineeringEvent, ArtifactScope):
    event.listen(_record, "before_update", _immutable)
    event.listen(_record, "before_delete", _immutable)

def _migrate(engine):
    """Small built-in migration for V0.2 local databases."""
    existing = inspect(engine).get_table_names()
    if "projects" not in existing:
        return
    additions = {
        "projects": {"source_type": "VARCHAR(30) NOT NULL DEFAULT 'blank'", "details": "JSON NOT NULL DEFAULT '{}'"},
        "artifacts": {"status": "VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED'", "workflow_step": "VARCHAR(50) NOT NULL DEFAULT ''"},
        "skill_runs": {"workflow_step": "VARCHAR(50) NOT NULL DEFAULT ''"},
    }
    with engine.begin() as connection:
        for table, columns in additions.items():
            found = {column["name"] for column in inspect(engine).get_columns(table)}
            for name, ddl in columns.items():
                if name not in found:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))

def database(url):
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    # Back up an existing SQLite database BEFORE the first additive V2 migration.
    # The online SQLite backup API includes committed WAL data; copying the main
    # file alone is not a reliable backup of an open database.
    tables = inspect(engine).get_table_names()
    if "projects" in tables and "project_version_state" not in tables:
        from pathlib import Path
        import sqlite3
        path = engine.url.database
        if engine.dialect.name == "sqlite" and path and path != ":memory:":
            source = Path(path).resolve()
            backups = source.parent / "backups"
            backups.mkdir(parents=True, exist_ok=True)
            backup = backups / (source.name + ".pre-v2-" + uid() + ".sqlite")
            with sqlite3.connect(source) as original, sqlite3.connect(backup) as copy:
                original.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("数据库备份校验失败，已停止升级")
    Base.metadata.create_all(engine)
    _migrate(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)

def serialize(obj):
    return {column.name: getattr(obj, column.name) for column in obj.__table__.columns}
