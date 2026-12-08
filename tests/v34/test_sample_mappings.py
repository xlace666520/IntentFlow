"""The structured teaching mappings preserve all authored sample text."""
import hashlib
import json
from pathlib import Path

from intentflow_core.learning_samples import sample_for, structured_example


def test_all_64_structured_examples_match_existing_sample_hashes_and_text():
    path = Path(__file__).resolve().parents[2] / 'intentflow_core/data/evidence/sample_revision_mappings.json'
    mappings = json.loads(path.read_text(encoding='utf-8'))['mappings']
    assert len(mappings) == len({row['sample_key'] for row in mappings}) == 64
    for row in mappings:
        sample = sample_for(row['round_no'], row['stage'], row['option_scope'])
        assert hashlib.sha256('\n'.join(sample.values()).encode()).hexdigest() == row['existing_text_sha256']
        assert structured_example(row['round_no'], row['stage'], row['option_scope']) == row
