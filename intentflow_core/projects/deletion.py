"""Explicit whole-project deletion; repository files remain on disk."""
from sqlalchemy import delete, select

from intentflow_core.models import (
    Artifact, ArtifactScope, Base, EngineeringObject, EngineeringRun, Project,
    Revision, SkillRun,
)


class ProjectBusy(ValueError):
    pass


def delete_project(session, project_id):
    project = session.get(Project, project_id)
    if project is None:
        return None

    generating = session.scalar(select(SkillRun.id).where(
        SkillRun.project_id == project_id, SkillRun.status == "GENERATING").limit(1))
    executing = session.scalar(select(EngineeringRun.id).where(
        EngineeringRun.project_id == project_id,
        EngineeringRun.status.in_(["QUEUED", "RUNNING", "CANCELLING"])).limit(1))
    verifying = session.scalar(select(Artifact.id).where(
        Artifact.project_id == project_id, Artifact.kind == "ChangeRecord",
        Artifact.data["status"].as_string() == "VERIFYING").limit(1))
    if generating or executing or verifying:
        raise ProjectBusy("项目有正在执行的分析或验证任务，请等待任务结束后再删除。")

    result = {"id": project.id, "name": project.name}
    indirect = {
        ArtifactScope.__tablename__: ArtifactScope.artifact_id.in_(
            select(Artifact.id).where(Artifact.project_id == project_id)),
        Revision.__tablename__: Revision.object_id.in_(
            select(EngineeringObject.id).where(EngineeringObject.project_id == project_id)),
    }
    # Delete children before parents, including records without a project_id.
    # Core deletes intentionally allow this explicit whole-project purge while
    # keeping ORM immutability rules for edits within surviving projects.
    for table in reversed(Base.metadata.sorted_tables):
        if table.name in indirect:
            condition = indirect[table.name]
        elif "project_id" in table.c:
            condition = table.c.project_id == project_id
        elif table is Project.__table__:
            condition = table.c.id == project_id
        else:
            continue
        session.execute(delete(table).where(condition))
    return result
