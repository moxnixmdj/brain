"""A4 expansion: real commit-pinned upstream repair tasks, measured cold.

Every task is a real unmodified upstream bug-fix commit (PROVENANCE.json pins
before/fixed commits, per-file sha256, and the selected unchanged upstream test
body). The measurement path is the identical cold apply-verified repair used
for the historical class. Repair success is a MEASUREMENT, not an assertion:
a failed repair is a real result that tightens the honest bound, and the
structural invariants below are what this file contracts on.
"""
from __future__ import annotations

import hashlib
import json
import time

import pytest

from canonical.tests.historical_repair_curriculum_v1 import execute
from canonical.tests.historical_repair_expansion_v1 import (
    FIXTURES, build_expansion_case, load_manifest,
)

CASE_IDS = ('singularize_ss', 'backoff_factor_one', 'chunked_negative_n')


def test_expansion_provenance_files_are_pinned():
    manifest = load_manifest()
    assert len(manifest['cases']) == 3
    assert {c['id'] for c in manifest['cases']} == set(CASE_IDS)
    for case in manifest['cases']:
        assert len(case['before_commit']) == 40
        assert len(case['fixed_commit']) == 40
        assert case['before_commit'] != case['fixed_commit']
        for row in case['files']:
            data = (FIXTURES / row['local_file']).read_bytes()
            assert hashlib.sha256(data).hexdigest() == row['sha256']
            assert row['commit'] in row['source_url']


@pytest.mark.parametrize('case_id', CASE_IDS)
def test_expansion_witness_fails_before_and_passes_after(tmp_path, case_id):
    """The fixture is self-auditing on every run: the selected unchanged
    upstream test body must fail against the pre-fix source and pass against
    the fixed source."""
    manifest = load_manifest()
    spec = next(c for c in manifest['cases'] if c['id'] == case_id)
    repo = tmp_path / 'witness'
    case = build_expansion_case(repo, spec, 'project')
    before_rc = execute('corpus', repo, case)['result']['returncode']
    assert before_rc != 0, 'pre-fix source must FAIL the selected upstream test'
    case['target'].write_bytes((FIXTURES / case_id / 'after.py').read_bytes())
    after_rc = execute('corpus', repo, case)['result']['returncode']
    assert after_rc == 0, 'fixed source must PASS the selected upstream test'


@pytest.mark.parametrize('case_id', CASE_IDS)
def test_expansion_cold_repair_measurement(tmp_path, case_id, record_property):
    """Cold baseline (retained learning disabled) through the identical
    apply-verified repair path; outcomes recorded, invariants asserted."""
    manifest = load_manifest()
    spec = next(c for c in manifest['cases'] if c['id'] == case_id)
    case = build_expansion_case(tmp_path, spec, 'project')
    protected = {p: p.read_bytes() for p in case['project'].glob('test_*.py')}
    before_sha = hashlib.sha256(case['target'].read_bytes()).hexdigest()
    started = time.monotonic()
    run = execute('apply', tmp_path, case)
    elapsed = round(time.monotonic() - started, 2)
    result = run['result']
    corpus_rc = execute('corpus', tmp_path, case)['result']['returncode']
    record_property('historical_expansion_run', json.dumps({
        'case_id': case_id,
        'repaired': bool(result.get('pass')),
        'applied': bool(result.get('applied')),
        'files_written': result.get('files_written'),
        'repair_search_invocations': result.get('repair_search_invocations'),
        'corpus_rc_after_apply': corpus_rc,
        'elapsed_s': elapsed,
        'worker_pid': run['pid'],
    }))
    # Structural invariants only -- the repair outcome is a measurement.
    assert isinstance(result.get('pass'), bool)
    assert isinstance(result.get('applied'), bool)
    target_path = case['args']['retained_learning']['target_path']
    if result.get('applied'):
        assert result.get('files_written') == [target_path]
        assert result['applied_source_sha256'][target_path] == hashlib.sha256(
            case['target'].read_bytes()).hexdigest()
        assert corpus_rc == 0
    else:
        assert hashlib.sha256(case['target'].read_bytes()).hexdigest() == before_sha
        assert corpus_rc != 0
    # The solver never edits the test file: the oracle stays upstream-unchanged.
    assert all(p.read_bytes() == data for p, data in protected.items())
