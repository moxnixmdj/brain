"""Measure the cold apply-verified repair path on the A4 expansion fixtures.

Writes canonical/verification/HISTORICAL_EXPANSION_MEASURE_20261203_V1.json:
per-case repaired/applied/files_written/corpus_rc/elapsed plus a summary.
This receipt is the measurement evidence the pre-action math gate consumes.
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from canonical.tests.historical_repair_curriculum_v1 import execute  # noqa: E402
from canonical.tests.historical_repair_expansion_v1 import (  # noqa: E402
    build_expansion_case, load_manifest,
)


def main() -> int:
    manifest = load_manifest()
    out: dict = {
        'schema': 'HISTORICAL_EXPANSION_MEASURE_V1',
        'measured_at': time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()),
        'path': 'cold apply-verified repair (retained_learning disabled), '
                'identical machinery to the historical class',
        'cases': [],
    }
    with tempfile.TemporaryDirectory(prefix='a4_measure_') as td:
        for i, spec in enumerate(manifest['cases']):
            repo = pathlib.Path(td) / f'case{i}'
            case = build_expansion_case(repo, spec, 'project')
            started = time.monotonic()
            run = execute('apply', repo, case)
            elapsed = round(time.monotonic() - started, 2)
            result = run['result']
            corpus_rc = execute('corpus', repo, case)['result']['returncode']
            row = {
                'id': spec['id'],
                'repository': spec['repository'],
                'fixed_commit': spec['fixed_commit'],
                'repaired': bool(result.get('pass')),
                'applied': bool(result.get('applied')),
                'files_written': result.get('files_written'),
                'repair_search_invocations': result.get('repair_search_invocations'),
                'corpus_rc_after_apply': corpus_rc,
                'elapsed_s': elapsed,
                'worker_pid': run['pid'],
            }
            out['cases'].append(row)
            print(json.dumps(row), flush=True)
    out['summary'] = {
        'tasks': len(out['cases']),
        'repaired': sum(1 for c in out['cases'] if c['repaired']),
    }
    receipt = ROOT / 'canonical' / 'verification' / 'HISTORICAL_EXPANSION_MEASURE_20261203_V1.json'
    receipt.write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
    print('wrote', receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
