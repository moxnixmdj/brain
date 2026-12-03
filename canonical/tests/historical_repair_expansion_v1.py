"""Generic builder for the A4 expansion fixtures (real commit-pinned upstream bugs).

Unlike `historical_repair_curriculum_v1.build_case` there is no hand-written
per-case consumer/audit: the oracle is the selected unchanged upstream test
body alone, repackaged with the dependency imports declared in PROVENANCE.json.
The case dict is compatible with `historical_repair_curriculum_v1.execute`.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / 'fixtures/historical_repair_expansion_v1'


def load_manifest() -> dict[str, Any]:
    return json.loads((FIXTURES / 'PROVENANCE.json').read_text())


def extract_selected_test(source: str, spec: Mapping[str, Any]) -> tuple[str, str]:
    """Return (test_file_source, body_sha256) for the selected upstream test.

    The body is extracted unchanged via AST. A class-method selection is
    re-indented into a unittest wrapper because ``ast.get_source_segment``
    slices the def line from its col_offset and therefore drops the member
    indent; only dependency imports are repackaged.
    """
    tree = ast.parse(source)
    kind = spec['selected_test_kind']
    if kind == 'function':
        node = next(n for n in tree.body
                    if isinstance(n, ast.FunctionDef) and n.name == spec['selected_test'])
        body = ast.get_source_segment(source, node)
        test_file = spec['imports'] + '\n\n' + body + '\n'
    elif kind == 'method':
        cls_name, meth_name = spec['selected_test'].split('.')
        cls = next(n for n in tree.body
                   if isinstance(n, ast.ClassDef) and n.name == cls_name)
        node = next(n for n in cls.body
                    if isinstance(n, ast.FunctionDef) and n.name == meth_name)
        seg = ast.get_source_segment(source, node)
        method = '    ' + seg  # restore the 4-space member indent
        test_file = (spec['imports'] + '\n\nimport unittest\n\n\n'
                     'class Selected(unittest.TestCase):\n' + method + '\n')
        body = method
    else:
        raise ValueError('unknown selected_test_kind: ' + kind)
    return test_file, hashlib.sha256(body.encode()).hexdigest()


def build_expansion_case(repo: Path, spec: Mapping[str, Any], role: str) -> dict[str, Any]:
    """Build the mini-project for one expansion case with `before.py` as source."""
    fixture = FIXTURES / spec['id']
    project = repo / role
    target = project / spec['source_path']
    target.parent.mkdir(parents=True, exist_ok=True)
    if spec['package'] == 'more_itertools':
        (target.parent / '__init__.py').write_bytes((fixture / 'support' / '__init__.py').read_bytes())
        (target.parent / 'recipes.py').write_bytes((fixture / 'support' / 'recipes.py').read_bytes())
    else:
        (target.parent / '__init__.py').write_text('')
    target.write_bytes((fixture / 'before.py').read_bytes())
    upstream = (fixture / 'upstream_tests.txt').read_text()
    test_src, body_sha = extract_selected_test(upstream, spec)
    test_path = project / 'test_upstream.py'
    test_path.write_text(test_src)
    contract = {'schema_version': 1,
                'scope_id': 'historical_expansion/' + spec['id'] + '/v1',
                'verification_kind': 'TEST_SUITE',
                'dependencies': {'python_major': 3},
                'preconditions': {'semantic_family': 'real_upstream_bugfix'}}
    args = {'source_root': role,
            'test_paths': [role + '/test_upstream.py'],
            'output_path': 'reports/' + role + '.json', 'timeout_s': 15,
            'max_guided_files': 2, 'max_guided_symbols_per_file': 2,
            'max_control_files': 2, 'max_control_symbols_per_file': 2,
            'mutations_per_file': 24, 'max_pair_candidates': 12,
            'retained_learning': {'enabled': False, 'db_path': 'memory/skills.sqlite',
                                  'target_path': role + '/' + spec['source_path'],
                                  'contract': contract,
                                  'context': {k: dict(contract[k])
                                              for k in ('dependencies', 'preconditions')}}}
    return {'args': args, 'project': project, 'target': target, 'test': test_path,
            'audit': None, 'case_id': spec['id'], 'upstream_test_body_sha256': body_sha}
