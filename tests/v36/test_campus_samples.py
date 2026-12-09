from intentflow_core.case_contracts import STAGES
from intentflow_core.cases.campus_adapter import CampusCaseAdapter


def test_campus_samples_cover_four_rounds_and_q_branch():
    adapter = CampusCaseAdapter()
    for option, rounds in [('M',range(1,5)),('Q',range(3,5))]:
        for number in rounds:
            for stage in STAGES:
                sample = adapter.stage_sample(number,stage,option)
                assert set(sample)=={'attempt','evidence','reflection'} and all(sample.values())
