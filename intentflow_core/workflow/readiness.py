"""Compute workflow progress from formal facts."""
from .input_builder import build
from .steps import STEPS

def workflow_state(service, project_id):
    from intentflow_core.versioning import Versioning
    current_objects = Versioning(service.s).current_artifacts(project_id)
    states = []
    current = STEPS[-1].id
    first_ready = None
    for definition in STEPS:
        assembled = build(service, project_id, definition.id, include_context=False)
        output_kinds = {
            "project-context": {"Context"}, "problem-evidence": {"Problem"},
            "specification": {"Specification"}, "engineering-intent": {"EngineeringIntent"},
            "software-change": {"ChangeRecord"}, "verification": {"Verification"},
            "runtime-outcome": {"EngineeringEvaluation"}, "next-change": set(),
        }[definition.id]
        completed = bool(output_kinds and any(
            source["kind"] in output_kinds for source in assembled["sources"]
        ))
        # Historic outputs never complete a new iteration.
        if output_kinds:
            completed = any(obj.kind in output_kinds and obj.status == "CONFIRMED" for obj in current_objects)
        from intentflow_core.teaching import is_teaching_case
        project = service.project(project_id)
        if is_teaching_case(project):
            latest = lambda kind: next((o for o in reversed(current_objects) if o.kind == kind and o.status == "CONFIRMED"), None)
            if definition.id == "software-change":
                from adapters.git import git, commit
                change = latest("ChangeRecord")
                completed = bool(change and change.data.get("implementation_submitted") and change.data.get("final_commit") == commit(project.repository, "HEAD")
                    and not git(project.repository, "status", "--porcelain").strip())
            elif definition.id == "verification":
                from adapters.git import git, commit
                result = latest("Verification")
                completed = bool(result and result.data.get("status") == "PASS" and result.data.get("final_commit") == commit(project.repository, "HEAD")
                    and not git(project.repository, "status", "--porcelain").strip())
            elif definition.id == "next-change":
                completed = project.details.get("teaching_round_status") == "COMPLETED"
            elif definition.id == "runtime-outcome":
                from adapters.git import git, commit
                evaluation, result, runtime = latest("EngineeringEvaluation"), latest("Verification"), latest("RuntimeEvidence")
                completed = bool(evaluation and result and runtime and result.data.get("status") == "PASS"
                    and result.data.get("final_commit") == commit(project.repository, "HEAD")
                    and runtime.data.get("code_commit") == result.data.get("final_commit")
                    and result.id in evaluation.sources and runtime.id in evaluation.sources
                    and not git(project.repository, "status", "--porcelain").strip())
        status = "completed" if completed else ("ready" if assembled["ready"] else "blocked")
        if first_ready is None and status == "ready":
            first_ready = definition.id
        states.append({**definition.as_dict(), "status": status, "missing": assembled["missing"]})
    current = first_ready or next((item["id"] for item in states if item["status"] == "blocked"), STEPS[-1].id)
    return {"current_step": current, "steps": states}
