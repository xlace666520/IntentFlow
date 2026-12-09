"""Read-only projection of recorded teaching and engineering provenance."""
from base64 import b64decode, urlsafe_b64encode
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import json
from subprocess import TimeoutExpired
from typing import Literal

from sqlalchemy import select

from adapters.git import commit, repository
from intentflow_core.models import (
    Artifact, ArtifactScope, Baseline, EngineeringDraft, EngineeringObject, Iteration,
    ProjectState, Revision, TeachingRound,
)
from intentflow_core.teaching import is_teaching_case, material_available, round_number
from intentflow_core.versioning import digest


NodeKind = Literal["MATERIAL", "CLAIM_SUBMISSION", "FEEDBACK", "DECISION", "MAINTENANCE_CONTRACT",
                   "SPECIFICATION", "ENGINEERING_INTENT", "CODE_COMMIT", "VERIFICATION", "EVENT_REPLAY",
                   "ROUND_FROZEN"]
ValidityState = Literal["VALID", "STALE", "SUPERSEDED", "MISSING_SOURCE"]

ARTIFACT_KINDS = {
    "Evidence": "MATERIAL", "Specification": "SPECIFICATION", "EngineeringIntent": "ENGINEERING_INTENT",
    "ChangeRecord": "CODE_COMMIT", "Verification": "VERIFICATION", "RuntimeEvidence": "VERIFICATION",
}
ARTIFACT_STAGES = {
    "Evidence": "problem-evidence", "Specification": "specification", "EngineeringIntent": "engineering-intent",
    "ChangeRecord": "software-change", "Verification": "verification", "RuntimeEvidence": "runtime-outcome",
}
DRAFT_KINDS = {
    "LEARNING_SUBMISSION_V2": "CLAIM_SUBMISSION", "LEARNING_FEEDBACK": "FEEDBACK",
    "DECISION_APPLIED": "DECISION", "MAINTENANCE_CONTRACT_APPLIED": "MAINTENANCE_CONTRACT",
    "TEACHING_EVENT": "EVENT_REPLAY", "TEACHING_EVENT_EXECUTION": "EVENT_REPLAY",
}
CODE_SOURCES = {"ChangeRecord": "final_commit", "Verification": "final_commit", "RuntimeEvidence": "code_commit"}


def teaching_round(value):
    return value if type(value) is int and 1 <= value <= 4 else None


@dataclass
class Node:
    node_id: str
    source_object_id: str
    node_kind: str
    created_at: str
    round_no: int | None
    stage: str | None
    iteration_number: int | None
    version_or_hash: str | None
    source_locator: dict
    upstream_node_ids: dict = field(default_factory=dict)
    validity_state: str = "VALID"
    invalidation_reason: str | None = None

    def mark(self, state, reason):
        priority = {"VALID": 0, "STALE": 1, "SUPERSEDED": 2, "MISSING_SOURCE": 3}
        if priority[state] > priority[self.validity_state]:
            self.validity_state, self.invalidation_reason = state, reason

    def link(self, parent, *, required=True, propagate=True):
        if parent is None:
            if required:
                self.mark("MISSING_SOURCE", "原始记录引用的上游来源不可用。")
            return
        if parent.node_id != self.node_id:
            self.upstream_node_ids[parent.node_id] = self.upstream_node_ids.get(parent.node_id, False) or propagate

    def payload(self):
        return {**vars(self), "upstream_node_ids": sorted(self.upstream_node_ids)}


class Timeline:
    def __init__(self, session, project):
        self.project = project
        pid = project.id
        self.state = session.get(ProjectState, pid)
        self.rounds = {row.number: row for row in session.scalars(
            select(TeachingRound).where(TeachingRound.project_id == pid))}
        self.baselines = {row.id: row for row in session.scalars(select(Baseline).where(Baseline.project_id == pid))}
        self.iterations = {row.id: row for row in session.scalars(select(Iteration).where(Iteration.project_id == pid))}
        self.iteration_by_baseline = {row.baseline_id: row for row in self.iterations.values()}
        artifact_rows = session.execute(select(Artifact, ArtifactScope)
            .outerjoin(ArtifactScope, ArtifactScope.artifact_id == Artifact.id).where(Artifact.project_id == pid))
        self.artifacts, self.scopes = {}, {}
        for artifact, scope in artifact_rows:
            self.artifacts[artifact.id] = artifact
            self.scopes[artifact.id] = scope
        self.drafts = {row.id: row for row in session.scalars(select(EngineeringDraft)
            .where(EngineeringDraft.project_id == pid, EngineeringDraft.kind.in_(DRAFT_KINDS)))}
        self.revisions = list(session.execute(select(Revision, EngineeringObject).join(EngineeringObject)
            .where(EngineeringObject.project_id == pid, EngineeringObject.kind.in_(ARTIFACT_KINDS))))
        self.current_round = round_number(project)
        self.frozen = {number: row for number, row in self.rounds.items() if row.status == "COMPLETED"}
        self.nodes = {}
        self.commit_nodes = defaultdict(list)
        self.contract_nodes = defaultdict(list)
        self.baseline_rounds = defaultdict(set)
        self.head = None
        if project.repository and self.active(self.current_round):
            try:
                self.head = commit(repository(project.repository), "HEAD")
            except (OSError, ValueError, TimeoutExpired):
                pass

    def active(self, number):
        return number == self.current_round and number not in self.frozen

    def node(self, prefix, object_id, kind, stamp, number, stage, iteration, version, **locator):
        node_id = f"{prefix}:{object_id}"
        node = Node(node_id, object_id, kind, stamp, number, stage,
                    iteration.number if iteration else None, version, locator)
        self.nodes[node_id] = node
        if number is None:
            node.mark("MISSING_SOURCE", "原始记录未保存可核对的教学轮次。")
        return node

    def check_scope(self, node, baseline_id, iteration):
        if not iteration or baseline_id not in self.baselines or iteration.baseline_id != baseline_id:
            node.mark("MISSING_SOURCE", "原始记录的工程基线或迭代来源不可用。")
        else:
            if node.round_no is not None:
                self.baseline_rounds[baseline_id].add(node.round_no)
            if self.active(node.round_no) and self.state and baseline_id != self.state.baseline_id:
                node.mark("STALE", "当前轮的工程基线已变化。")

    def add_artifacts(self):
        for key, row in self.artifacts.items():
            kind = ARTIFACT_KINDS.get(row.kind)
            code = row.data.get(CODE_SOURCES.get(row.kind, ""))
            if not kind or (row.kind == "ChangeRecord" and not code):
                continue
            scope = self.scopes[key]
            iteration = self.iterations.get(scope.iteration_id) if scope else None
            number = teaching_round(row.data.get("teaching_round"))
            version = code or row.data.get("material_hash") or row.data.get("material_version") or digest(row.data)
            node = self.node("artifact", key, kind, row.created_at, number,
                             row.workflow_step or ARTIFACT_STAGES[row.kind], iteration, version, artifact_id=key, title=row.title)
            if scope and kind != "MATERIAL":
                self.check_scope(node, scope.baseline_id, iteration)
            elif kind != "MATERIAL":
                node.mark("MISSING_SOURCE", "历史成果未保存工程基线或迭代来源。")
            if row.status == "SUPERSEDED":
                node.mark("SUPERSEDED", "已有同阶段的新确认成果。")
            if kind == "MATERIAL" and self.active(number) and not material_available(self.project, row, number):
                node.mark("SUPERSEDED", "当前案例已绑定新版材料。")
            if code:
                node.source_locator["commit"] = code
                if kind == "CODE_COMMIT":
                    self.commit_nodes[(number, code)].append(node)
                if self.active(number) and self.head and code != self.head:
                    node.mark("STALE", "当前仓库提交与此记录的固定提交不同。")
                if self.active(number) and self.project.repository and not self.head:
                    node.mark("MISSING_SOURCE", "当前仓库的提交来源不可读取。")

    def round_for_draft(self, row):
        value = row.content
        if row.kind == "LEARNING_FEEDBACK":
            previous = self.drafts.get(value.get("submission_id"))
            return self.round_for_draft(previous) if previous and previous.kind == "LEARNING_SUBMISSION_V2" else None
        basis = value.get("basis") or value.get("expected_basis") or value.get("resolution_basis") or {}
        if row.kind == "DECISION_APPLIED":
            return teaching_round(basis.get("round_no") or basis.get("round")) or 3
        if row.kind in ("MAINTENANCE_CONTRACT_APPLIED", "TEACHING_EVENT", "TEACHING_EVENT_EXECUTION"):
            return teaching_round(basis.get("round_no") or basis.get("round")) or 4
        return teaching_round(basis.get("round_no"))

    def add_drafts(self):
        for key, row in self.drafts.items():
            value = row.content
            kind = DRAFT_KINDS[row.kind]
            number = self.round_for_draft(row)
            baseline_id = row.baseline_id
            if row.kind == "TEACHING_EVENT":
                baseline_id = value.get("resolution_basis", {}).get("baseline_id", baseline_id)
            iteration = self.iteration_by_baseline.get(baseline_id)
            stage = value.get("stage")
            locator = {}
            version = None
            if kind == "CLAIM_SUBMISSION":
                locator["submission_id"] = key
                version = value.get("payload_hash")
            elif kind == "FEEDBACK":
                submission_id = value.get("submission_id")
                submission = self.drafts.get(submission_id)
                if submission and submission.kind == "LEARNING_SUBMISSION_V2":
                    locator["submission_id"] = submission_id
                    stage = submission.content.get("stage")
                version = value.get("ruleset_hash") or value.get("rubric_version")
            elif kind in ("DECISION", "MAINTENANCE_CONTRACT"):
                stage = "specification"
                result = value.get("result", {})
                version = result.get("contract_hash") or value.get("after_contract", {}).get("contract_hash")
                if kind == "DECISION":
                    locator["decision_revision_id"] = key
                    for n, contract in value.get("snapshot", {}).get("contracts", {}).items():
                        if n in ("1", "2", "3", "4") and contract.get("contract_hash"):
                            self.contract_nodes[(int(n), contract["contract_hash"])].append(key)
                elif version:
                    self.contract_nodes[(number, version)].append(key)
            else:
                stage = "runtime-outcome"
                event_id = key if row.kind == "TEACHING_EVENT" else value.get("instance_id")
                if event_id in self.drafts and self.drafts[event_id].kind == "TEACHING_EVENT":
                    locator["event_id"] = event_id
                code = value.get("fixed_commit")
                if code:
                    locator["commit"] = code
                version = value.get("output_hash") or code or value.get("trigger_hash") or value.get("definition_revision")
            node = self.node("draft", key, kind, row.created_at, number, stage, iteration, version, **locator)
            if row.kind not in ("MAINTENANCE_CONTRACT_APPLIED", "DECISION_APPLIED"):
                self.check_scope(node, baseline_id, iteration)
            elif iteration and number is not None:
                self.baseline_rounds[row.baseline_id].add(number)
            if row.status == "SUPERSEDED" or (row.kind == "TEACHING_EVENT" and value.get("successor_id")):
                node.mark("SUPERSEDED", "已有后继事件记录。")
            if row.kind == "TEACHING_EVENT_EXECUTION" and self.active(number) and self.head and code and code != self.head:
                node.mark("STALE", "当前仓库提交与事件执行所固定的提交不同。")

    def add_baselines(self):
        for number, row in self.frozen.items():
            baseline_id = row.snapshot.get("baseline_id")
            if baseline_id:
                self.baseline_rounds[baseline_id].add(number)
        if self.state and self.active(self.current_round):
            self.baseline_rounds[self.state.baseline_id].add(self.current_round)
        for key, row in self.baselines.items():
            if not row.code_commit:
                continue
            rounds = self.baseline_rounds[key]
            number = next(iter(rounds)) if len(rounds) == 1 else None
            self.node("baseline", key, "CODE_COMMIT", row.created_at, number, "software-change",
                      self.iteration_by_baseline.get(key), row.code_commit, commit=row.code_commit, title=row.title)

    def artifact_link(self, node, source_id, seen=None, *, propagate=True):
        source = self.artifacts.get(source_id)
        if source is None:
            node.link(None)
            return
        parent = self.nodes.get(f"artifact:{source_id}")
        if parent:
            node.link(parent, propagate=propagate)
        else:
            # Formal provenance may pass through Context, Problem or an open change.
            seen = seen if seen is not None else set()
            if source_id in seen:
                return
            seen.add(source_id)
            if propagate and source.status == "SUPERSEDED":
                node.mark("STALE", "上游确认成果已被新版本替代。")
            for key in source.sources:
                self.artifact_link(node, key, seen, propagate=propagate)

    def citations(self, node, values, id_field):
        displayed = []
        for ref in values:
            key = ref.get(id_field)
            item = self.artifacts.get(key)
            self.artifact_link(node, key)
            if item is None:
                continue
            if item.kind == "Evidence":
                from intentflow_core.case_materials import reference
                material = reference(item)
                expected_version = ref.get("source_version") or ref.get("version")
                expected_hash = ref.get("raw_sha256") or ref.get("material_hash")
                if ((expected_version and expected_version != material["version"])
                        or (expected_hash and expected_hash != material["hash"])):
                    node.mark("MISSING_SOURCE", "当前原件与记录引用的材料版本或哈希不符。")
            elif ref.get("code_commit") and ref["code_commit"] != item.data.get(CODE_SOURCES.get(item.kind, "")):
                node.mark("MISSING_SOURCE", "执行记录已无法核对引用所固定的提交。")
            if item.kind == "Evidence":
                displayed.append({"id": key, **{field: ref[field] for field in ("line_from", "line_to") if field in ref}})
            elif item.kind in CODE_SOURCES:
                displayed.append({"id": key, "source_type": "execution"})
        if displayed:
            node.source_locator["citations"] = displayed

    def connect_contract(self, node, version):
        keys = self.contract_nodes.get((node.round_no, version), ())
        if len(keys) == 1:
            node.link(self.nodes[f"draft:{keys[0]}"])
        if self.active(node.round_no) and version:
            active = (self.project.details.get("maintenance_contracts", {}).get(str(node.round_no))
                      or self.project.details.get("decision_contracts", {}).get(str(node.round_no)) or {})
            if active.get("contract_hash") and version != active["contract_hash"]:
                node.mark("STALE", "当前轮的业务合同哈希已变化。")

    def build(self):
        self.add_artifacts()
        self.add_drafts()
        self.add_baselines()
        for key, row in self.artifacts.items():
            node = self.nodes.get(f"artifact:{key}")
            if node is None:
                continue
            for source_id in row.sources:
                self.artifact_link(node, source_id)
                source = self.artifacts.get(source_id)
                if (row.kind == "Verification" and source and source.kind == "ChangeRecord"
                        and row.data.get("final_commit") != source.data.get("final_commit")):
                    node.mark("STALE", "上游变更已登记不同的固定提交。")
            self.connect_contract(node, row.data.get("contract_hash") or row.data.get("decision_contract_hash"))
        for key, row in self.drafts.items():
            self.connect_draft(self.nodes[f"draft:{key}"], row)
        self.add_revisions()
        self.add_frozen_rounds()
        self.propagate()
        return self.nodes.values()

    def connect_draft(self, node, row):
        value = row.content
        kind = row.kind
        link_draft = lambda key, **args: node.link(self.nodes.get(f"draft:{key}"), **args)
        if kind == "LEARNING_SUBMISSION_V2":
            self.citations(node, value.get("citations", []), "source_id")
            if value.get("parent_submission_id"):
                link_draft(value["parent_submission_id"], propagate=False)
            if (key := value.get("basis", {}).get("decision_revision_id")):
                link_draft(key)
            self.connect_contract(node, value.get("basis", {}).get("contract_hash"))
        elif kind == "LEARNING_FEEDBACK":
            link_draft(value.get("submission_id"))
        elif kind == "DECISION_APPLIED":
            self.citations(node, value.get("evidence_refs", []), "id")
            selected = self.project.details.get("decision_selection", {}).get("decision_revision_id")
            if self.active(node.round_no) and selected and selected != row.id:
                node.mark("SUPERSEDED", "当前项目已确认另一项决策。")
        elif kind == "MAINTENANCE_CONTRACT_APPLIED":
            link_draft(value.get("instance_id"), propagate=False)
            self.connect_contract(node, value.get("before_contract", {}).get("contract_hash"))
        elif kind == "TEACHING_EVENT":
            for evidence in value.get("trigger_basis", {}).get("evidence_artifact_ids", []):
                self.artifact_link(node, evidence)
            if value.get("predecessor_id"):
                link_draft(value["predecessor_id"], propagate=False)
            self.connect_contract(node, value.get("resolution_basis", {}).get("contract_hash"))
        elif kind == "TEACHING_EVENT_EXECUTION":
            historical = value.get("mode") == "historical_diagnostic"
            link_draft(value.get("instance_id"), propagate=not historical)
            matches = self.commit_nodes.get((node.round_no, value.get("fixed_commit")), [])
            if len(matches) == 1:
                node.link(matches[0], propagate=not historical)
            if not historical:
                self.connect_contract(node, value.get("contract_hash"))

    def add_revisions(self):
        # The first revision is the engineering identity of an artifact already shown above.
        # Later revisions and independently confirmed baseline members have their own identity.
        round_by_revision = defaultdict(set)
        baseline_by_revision = defaultdict(set)
        for row in self.baselines.values():
            for revision_id in row.members.values():
                round_by_revision[revision_id].update(self.baseline_rounds[row.id])
                baseline_by_revision[revision_id].add(row.id)
        for revision, obj in self.revisions:
            artifact = self.nodes.get(f"artifact:{obj.id}")
            if artifact and revision.number == 1:
                artifact.source_locator["revision_id"] = revision.id
                if obj.kind in ("Specification", "EngineeringIntent"):
                    artifact.version_or_hash = revision.content_hash
                continue
            kind = ARTIFACT_KINDS[obj.kind]
            if kind not in ("SPECIFICATION", "ENGINEERING_INTENT"):
                continue
            rounds = round_by_revision[revision.id]
            number = teaching_round(revision.content.get("teaching_round"))
            number = number or (artifact.round_no if artifact else None)
            if number is None and len(rounds) == 1:
                number = next(iter(rounds))
            bases = baseline_by_revision[revision.id]
            iteration = self.iteration_by_baseline.get(next(iter(bases))) if len(bases) == 1 else None
            node = self.node("revision", revision.id, kind, revision.created_at, number, ARTIFACT_STAGES[obj.kind],
                             iteration, revision.content_hash, title=revision.title, revision_id=revision.id,
                             **({"artifact_id": obj.id} if artifact else {}))
            if obj.current_revision != revision.id and self.active(number):
                node.mark("SUPERSEDED", "工程对象已有后续修订。")
            if artifact:
                node.link(artifact, propagate=False)

    def add_frozen_rounds(self):
        for number, row in self.frozen.items():
            snapshot = row.snapshot
            base = self.baselines.get(snapshot.get("baseline_id"))
            code = snapshot.get("code_commit")
            iteration = self.iteration_by_baseline.get(base.id) if base else None
            key = f"round:{number}"
            node = self.node("teaching", key, "ROUND_FROZEN", row.ended_at, number, None,
                             iteration, code, **({"commit": code} if code else {}))
            if not base or not code or not row.ended_at or not snapshot.get("artifact_ids"):
                node.mark("MISSING_SOURCE", "历史冻结记录缺少基线、提交、完成时间或成果清单。")
            if base:
                node.link(self.nodes.get(f"baseline:{base.id}"), required=False, propagate=False)
            for artifact_id in snapshot.get("artifact_ids", []):
                self.artifact_link(node, artifact_id, propagate=False)
            checks = {check.get("id") for check in snapshot.get("checks", []) if check.get("passed")}
            for event in self.drafts.values():
                if event.kind != "TEACHING_EVENT" or event.content.get("event_id") not in checks:
                    continue
                resolution = event.content.get("latest_resolution") or {}
                if resolution.get("fixed_commit") == code and resolution.get("execution_id"):
                    node.link(self.nodes.get(f'draft:{resolution["execution_id"]}'), propagate=False)

    def propagate(self):
        children = defaultdict(list)
        for node in self.nodes.values():
            for parent, propagates in node.upstream_node_ids.items():
                if propagates:
                    children[parent].append(node)
        pending = [node for node in self.nodes.values() if node.validity_state != "VALID"]
        for parent in pending:
            for child in children[parent.node_id]:
                previous = child.validity_state
                state = "MISSING_SOURCE" if parent.validity_state == "MISSING_SOURCE" else "STALE"
                child.mark(state, f"上游来源状态已变化。{parent.invalidation_reason}")
                if previous != child.validity_state:
                    pending.append(child)


def source_detail(service, pid, node_id):
    project = service.project(pid)
    if not is_teaching_case(project):
        return None
    timeline = Timeline(service.s, project)
    timeline.build()
    node = timeline.nodes.get(node_id)
    if not node:
        return None
    teaching_round = timeline.rounds.get(node.round_no)
    if teaching_round and teaching_round.status == "LOCKED":
        return None
    prefix, key = node_id.split(":", 1)
    if prefix == "draft":
        value = timeline.drafts[key].content
        if node.node_kind == "DECISION":
            return {field: value[field] for field in ("option_id", "reason", "evidence_refs", "snapshot", "result")
                    if field in value}
        if node.node_kind == "MAINTENANCE_CONTRACT":
            return {field: value[field] for field in ("instance_id", "before_contract", "after_contract", "result")
                    if field in value}
        return value
    if prefix == "artifact":
        return timeline.artifacts[key].data
    if prefix == "revision":
        return service.s.get(Revision, key).content
    if prefix == "teaching" and teaching_round:
        return teaching_round.snapshot
    return node.payload()


def page(service, pid, *, round_no=None, node_kind=None, validity_state=None, cursor=None, limit=50):
    project = service.project(pid)
    if not is_teaching_case(project):
        return {"nodes": [], "next_cursor": None}
    boundary = None
    scope = [pid, round_no, node_kind, validity_state]
    if cursor is not None:
        try:
            saved_scope, stamp, node_id = json.loads(b64decode(cursor, altchars=b"-_", validate=True))
            if saved_scope != scope or not isinstance(stamp, str) or not isinstance(node_id, str) or not node_id:
                raise ValueError
            if stamp:
                datetime.fromisoformat(stamp)
            boundary = (stamp, node_id)
        except (ValueError, TypeError, UnicodeError):
            raise ValueError("时间线游标无效或不匹配当前筛选条件。") from None

    def key(node):
        return node.created_at, node.node_id

    nodes = sorted((node for node in Timeline(service.s, project).build()
                    if (round_no is None or node.round_no == round_no)
                    and (node_kind is None or node.node_kind == node_kind)
                    and (validity_state is None or node.validity_state == validity_state)
                    and (boundary is None or key(node) < boundary)),
                   key=key, reverse=True)
    next_cursor = None
    if len(nodes) > limit:
        next_cursor = urlsafe_b64encode(json.dumps([scope, *key(nodes[limit - 1])]).encode()).decode("ascii")
    return {"nodes": [node.payload() for node in nodes[:limit]], "next_cursor": next_cursor}
