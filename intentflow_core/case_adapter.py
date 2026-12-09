"""Case-specific services are supplied by adapters shipped with IntentFlow."""
from pathlib import Path
from types import MappingProxyType
from typing import Protocol

from intentflow_core.models import Project
from intentflow_core.cases.property_adapter import PropertyCaseAdapter
from intentflow_core.cases.campus_adapter import CampusCaseAdapter


class CaseAdapter(Protocol):
    case_id: str
    adapter_id: str

    def create_case_project(self, service, name: str, description: str, ai: dict | None, agile: dict) -> Project: ...
    def contract(self, project: Project, round_no: int | None = None) -> dict: ...
    def material_manifest(self, root: Path, round_no: int) -> list[dict]: ...
    def decision_options(self, root: Path) -> dict: ...
    def compile_decision_contract(self, option_id: str, round_no: int) -> dict: ...
    def prototype_initial_state(self, round_no: int, contract: dict) -> dict: ...
    def prototype_action(self, state: dict, round_no: int, contract: dict, payload: dict) -> dict: ...
    def reference_files(self, root: Path, round_no: int, option_id: str | None = None) -> dict[str, str]: ...
    def run_round_verification_fixture(self, repo_copy: Path, round_no: int, contract: dict,
                                       event_fixture: dict | None = None) -> dict: ...
    def stage_sample(self, round_no: int, stage: str, option_id: str | None = None) -> tuple[str, str, str]: ...


# A package only names a key; these are fixed software capabilities, not import paths.
ADAPTER_REGISTRY = MappingProxyType({
    'property-management': PropertyCaseAdapter(),
    'campus-enrollment': CampusCaseAdapter(),
})


def for_case(project):
    details = project.details
    if not details.get('teaching_mode'):
        return None
    identity = details.get('adapter_id') or details.get('example_kind')
    adapter = ADAPTER_REGISTRY.get(identity)
    if adapter and details.get('case_id', identity) != adapter.case_id:
        raise ValueError('项目案例与已登记适配器不一致')
    if not adapter and details.get('adapter_id'):
        raise ValueError('项目缺少已登记的案例适配器')
    return adapter
