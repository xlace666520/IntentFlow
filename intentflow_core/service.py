"""Domain operations. No model suggestion bypasses human confirmation."""
from pathlib import Path
import json
import shutil
from sqlalchemy import select, update
from intentflow_core.models import Project, Artifact, SkillRun, serialize, uid
from intentflow_core.rules import target_passed
from adapters.git import repository, context, commit, git, verify
from skill_runtime import load, validate

KINDS = {"Evidence", "Context", "Problem", "Requirement", "ChangeProposal", "Specification",
         "EngineeringIntent", "ChangeRecord", "Verification", "RuntimeEvidence",
         "EngineeringEvaluation", "CandidateProblem", "VerificationPlan"}

class Service:
    def __init__(self, session, data_root, root):
        self.s = session
        self.data_root = Path(data_root)
        self.root = Path(root)

    def project(self, project_id):
        p = self.s.get(Project, project_id)
        if not p:
            raise ValueError("Project not found")
        return p

    def artifact(self, project_id, artifact_id, kind=None):
        obj = self.s.get(Artifact, artifact_id)
        if not obj or obj.project_id != project_id or (kind and obj.kind != kind):
            raise ValueError("Invalid source or cross-project reference")
        return obj

    def put(self, project_id, kind, title, data, sources=(), actor="local-user"):
        self.project(project_id)
        for source in sources:
            self.artifact(project_id, source)
        obj = Artifact(project_id=project_id, kind=kind, title=title, data=data,
                       sources=list(sources), actor=actor)
        self.s.add(obj)
        self.s.flush()
        return obj

    def create_project(self, name, description, mode, repo_path=""):
        repo = ""
        if mode == "git":
            repo = str(repository(repo_path))
        elif mode == "case":
            source = self.root / "examples" / "campus-activity-half-finished"
            target = self.data_root / "repositories" / uid()
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", ".git"))
            git(target, "init", "-b", "main")
            git(target, "add", ".")
            git(target, "-c", "user.name=IntentFlow", "-c", "user.email=local@intentflow.invalid",
                "commit", "-m", "Initial teaching project: source and raw evidence")
            repo = str(target)
        elif mode != "blank":
            raise ValueError("Unknown project mode")
        p = Project(name=name, description=description, repository=repo)
        self.s.add(p)
        self.s.flush()
        if mode == "case":
            for material in sorted((Path(repo) / "case-materials").iterdir()):
                if material.is_file():
                    self.put(p.id, "Evidence", material.name,
                             {"type": "Document", "content": material.read_text(encoding="utf-8"),
                              "origin": str(material.relative_to(repo))})
        return p

    def project_context(self, project_id):
        p = self.project(project_id)
        return {"project": serialize(p), "repository": context(p.repository) if p.repository else {}}

    def link_repository(self, project_id, path):
        p = self.project(project_id)
        if p.repository:
            raise ValueError("Repository already linked; create another project to change repositories")
        p.repository = str(repository(path))
        self.s.flush()
        return p

    def start_skill(self, project_id, skill_id, sources, mode="manual", provider=None):
        skill = load(skill_id)
        objects = [self.artifact(project_id, i) for i in dict.fromkeys(sources)]
        kinds = {o.kind for o in objects}
        required = skill["requires_sources"]
        if skill_id == "evidence-analysis":
            if not kinds.intersection(required):
                raise ValueError("Select raw Evidence or RuntimeEvidence")
        elif not set(required).issubset(kinds):
            raise ValueError("Missing confirmed sources: " + ", ".join(required))
        if skill_id == "outcome-evaluation":
            self.evaluation_preview(project_id, objects)
        inputs = {"project_context": self.project_context(project_id),
                  "sources": [serialize(o) for o in objects]}
        validate(skill["input_schema"], inputs)
        if mode not in {"manual", "llm"}:
            raise ValueError("Unknown skill mode")
        suggestion = {}
        if mode == "llm":
            if provider is None:
                raise ValueError("No LLM configured; manual mode is fully available")
            suggestion = provider.suggest(skill, inputs)
            validate(skill["output_schema"], suggestion)
        run = SkillRun(project_id=project_id, skill_id=skill_id, version=skill["version"],
                       mode=mode, sources=[o.id for o in objects], inputs=inputs, suggestion=suggestion)
        self.s.add(run)
        self.s.flush()
        return run

    def evaluation_preview(self, project_id, objects):
        if sum(o.kind == "Verification" for o in objects) != 1 or sum(o.kind == "RuntimeEvidence" for o in objects) != 1:
            raise ValueError("Select exactly one verification and one after-evidence record")
        ver = next((o for o in objects if o.kind == "Verification"), None)
        after = next((o for o in objects if o.kind == "RuntimeEvidence"), None)
        if not ver or not after or ver.id not in after.sources:
            raise ValueError("After evidence must reference the selected verification")
        change = self.artifact(project_id, ver.sources[0], "ChangeRecord")
        intent = self.artifact(project_id, change.sources[0], "EngineeringIntent")
        passed, gaps = target_passed(intent.data["field_target"], after.data["metrics"])
        before = []
        seen = set()
        def walk(obj):
            if obj.id in seen:
                return
            seen.add(obj.id)
            if obj.kind in {"Evidence", "RuntimeEvidence"}:
                before.append(serialize(obj))
            for source in obj.sources:
                walk(self.artifact(project_id, source))
        walk(intent)
        return {"implementation_result": ver.data["status"],
                "field_outcome": "PASS" if passed else "NOT_MET",
                "metric_gaps": gaps, "before_evidence": before,
                "after_evidence": serialize(after), "field_target": intent.data["field_target"]}

    def review(self, project_id, run_id, decision, output, checklist):
        run = self.s.get(SkillRun, run_id)
        if not run or run.project_id != project_id or run.status != "DRAFT":
            raise ValueError("Skill run is absent or already reviewed")
        if decision == "reject":
            claimed = self.s.execute(update(SkillRun).where(SkillRun.id == run.id, SkillRun.status == "DRAFT").values(status="REJECTED"))
            if claimed.rowcount != 1:
                raise ValueError("Skill run already reviewed")
            run.suggestion = output
            self.s.flush()
            return []
        if decision != "accept":
            raise ValueError("Review decision must be accept or reject")
        skill = load(run.skill_id)
        if len(checklist) != len(skill["checklist"]) or not all(checklist):
            raise ValueError("Complete all human review checks")
        validate(skill["output_schema"], output)
        objects = [self.artifact(project_id, i) for i in run.sources]
        if run.skill_id == "intent-design":
            for key in ("allowed_scope", "protected_scope"):
                if any(p.startswith(("/", "\\")) or ".." in p.replace("\\", "/").split("/") or ":" in p for p in output[key]):
                    raise ValueError("Scope globs must be repository-relative")
            _, gaps = target_passed(output["field_target"], {})
            if any(g.startswith("unsupported") for g in gaps):
                raise ValueError("Unsupported field target expression")
        if run.skill_id == "outcome-evaluation":
            preview = self.evaluation_preview(project_id, objects)
            if output["recommended_action"] == "CLOSE" and (
                preview["implementation_result"] != "PASS" or preview["field_outcome"] != "PASS" or output["new_problem"].strip()
            ):
                raise ValueError("CLOSE requires passed implementation, achieved field targets and no new problem")
            output = {**output, **preview}
        # Conditional update serializes accept/reject and prevents duplicate objects.
        claimed = self.s.execute(update(SkillRun).where(SkillRun.id == run.id, SkillRun.status == "DRAFT")
                                 .values(status="ACCEPTED"))
        if claimed.rowcount != 1:
            raise ValueError("Skill run already reviewed")
        ids = []
        sources = list(run.sources)
        if run.skill_id == "requirement-engineering":
            proposal = self.put(project_id, "ChangeProposal", output["title"],
                                {"why_change": output["why_change"], "decision": output["decision"],
                                 "skill_run": run.id}, sources)
            ids.append(proposal.id)
            if output["decision"] != "GO":
                run.result_ids = ids
                run.suggestion = output
                return ids
            requirement = self.put(project_id, "Requirement", output["title"], output, sources + [proposal.id])
            ids.append(requirement.id)
            sources += [proposal.id, requirement.id]
        kind = skill["outputs"][0]
        formal = self.put(project_id, kind, output.get("title", skill["name"]),
                          {**output, "skill_run": run.id}, sources)
        ids.append(formal.id)
        if kind == "EngineeringEvaluation" and output["new_problem"].strip():
            candidate = self.put(project_id, "CandidateProblem", output["new_problem"],
                                 {"observation": output["new_problem"], "status": "AWAITING_CONFIRMATION"},
                                 [formal.id] + run.sources)
            ids.append(candidate.id)
        run.result_ids = ids
        run.suggestion = output
        self.s.flush()
        return ids

    def start_change(self, project_id, intent_id, branch=""):
        intent = self.artifact(project_id, intent_id, "EngineeringIntent")
        p = self.project(project_id)
        root = repository(p.repository)
        baseline = commit(root, "HEAD")
        if branch:
            git(root, "check-ref-format", "--branch", branch)
            git(root, "branch", branch, baseline)
        return self.put(project_id, "ChangeRecord", "Manual change",
                        {"baseline_commit": baseline, "branch": branch, "status": "OPEN"},
                        [intent.id])

    def submit_change(self, project_id, change_id, final_ref):
        change = self.artifact(project_id, change_id, "ChangeRecord")
        if change.data["status"] != "OPEN":
            raise ValueError("Change already submitted; begin a new change")
        claimed = self.s.execute(update(Artifact).where(
            Artifact.id == change.id, Artifact.data["status"].as_string() == "OPEN"
        ).values(data={**change.data, "status": "VERIFYING"}))
        if claimed.rowcount != 1:
            raise ValueError("Change is already being verified")
        p = self.project(project_id)
        intent = self.artifact(project_id, change.sources[0], "EngineeringIntent")
        result = verify(p.repository, change.data["baseline_commit"], final_ref, intent.data)
        result["traceability"] = list(change.sources)
        change.data = {**change.data, "final_commit": result["final_commit"], "status": "VERIFIED"}
        return self.put(project_id, "Verification", "Git and tests: " + result["status"],
                        result, [change.id], actor="deterministic-engine")
