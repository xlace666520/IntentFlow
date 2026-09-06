"""The public V1.0 workflow contract."""
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class WorkflowStep:
    id: str
    title: str
    required_input: tuple[str, ...]
    optional_input: tuple[str, ...]
    skill: str | None
    ai_context: tuple[str, ...]
    candidate_output: str
    confirmed_output: str
    entry_gate: str
    exit_gate: str
    next_action: str

    def as_dict(self):
        value = asdict(self)
        value["required_input"] = list(self.required_input)
        value["optional_input"] = list(self.optional_input)
        value["ai_context"] = list(self.ai_context)
        return value

STEPS = (
    WorkflowStep("project-context", "项目理解", ("Project", "Repository or project description"), ("Raw Evidence",),
                 "project-understanding", ("README", "Repository Tree", "Language", "Test Structure", "Git History", "Raw Materials"),
                 "Candidate Project Context", "PROJECT_CONTEXT", "Project exists", "PROJECT_CONTEXT confirmed", "Analyze problem and evidence"),
    WorkflowStep("problem-evidence", "问题与证据", ("PROJECT_CONTEXT", "Raw Evidence"), ("Candidate Problem", "Runtime Evidence"),
                 "evidence-analysis", ("Project Context", "Visible Evidence"),
                 "Candidate Problem", "PROBLEM", "Project context and visible evidence exist", "PROBLEM confirmed", "Define specification"),
    WorkflowStep("specification", "需求规格", ("Confirmed Problem", "Supporting Evidence", "Project Context"), (),
                 "requirement-engineering", ("Confirmed Problem", "Supporting Evidence", "Project Context"),
                 "Candidate Specification", "SPECIFICATION", "Confirmed Problem exists", "GO proposal and SPECIFICATION confirmed", "Design engineering intent"),
    WorkflowStep("engineering-intent", "工程意图", ("SPECIFICATION", "Repository Context"), ("Related Evidence",),
                 "intent-design", ("Specification", "Repository Structure", "Related Evidence"),
                 "Candidate Engineering Intent", "ENGINEERING_INTENT", "Specification and Git repository exist", "ENGINEERING_INTENT confirmed", "Start external software change"),
    WorkflowStep("software-change", "软件变更", ("ENGINEERING_INTENT", "Repository"), (), None, (),
                 "Open Change Record", "CHANGE_RECORD", "Engineering intent and Git repository exist", "Baseline commit recorded", "Develop externally and submit final commit"),
    WorkflowStep("verification", "工程验证", ("Engineering Intent", "Change Record", "Git Diff", "Tests"), (), None, (),
                 "Verification evidence", "VERIFICATION", "Open change and final commit exist", "Deterministic L1-L4 verdict recorded", "Record runtime evidence"),
    WorkflowStep("runtime-outcome", "效果评估", ("Before Evidence", "VERIFICATION", "After Runtime Evidence", "Field Target"), (),
                 "outcome-evaluation", ("Deterministic metric comparison", "Verification", "Before/After Evidence"),
                 "Candidate Evaluation", "ENGINEERING_EVALUATION", "Verification and linked after evidence exist", "Next action confirmed", "Close, observe, adjust or rollback"),
    WorkflowStep("next-change", "下一轮改进", ("ENGINEERING_EVALUATION",), ("Candidate Problem",), None, (),
                 "Candidate Problem", "Next workflow cycle", "Evaluation action exists", "ADJUST candidate is confirmed as a Problem before reuse", "Return to problem and evidence"),
)

BY_ID = {item.id: item for item in STEPS}

def step(step_id):
    try:
        return BY_ID[step_id]
    except KeyError:
        raise ValueError("Unknown workflow step") from None

def contract():
    return [item.as_dict() for item in STEPS]
