"""SQLAlchemy persistence; immutable versioned objects and explicit provenance."""
import uuid
from datetime import datetime, timezone
from sqlalchemy import JSON, String, Text, ForeignKey, create_engine, inspect, text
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
    Base.metadata.create_all(engine)
    _migrate(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)

def serialize(obj):
    return {column.name: getattr(obj, column.name) for column in obj.__table__.columns}
