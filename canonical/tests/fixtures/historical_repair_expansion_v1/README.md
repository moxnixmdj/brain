# Historical repair expansion (A4)

Three NEW real, unmodified, commit-pinned upstream bug-fix tasks widening the
real-task distribution beyond the original four historical fixtures. Every task
is a genuine upstream bug: `before.py` is the exact source file at the fix
commit's parent, `after.py` at the fix commit, `upstream_tests.txt` the exact
upstream test file at the fix commit. No bug is injected; nothing is designed.

Qualification rule (same spirit as `historical_repair_projects_v1`): the
selected unchanged upstream test body must FAIL against `before.py` and PASS
against `after.py`. Bodies are extracted via AST; a class-method selection is
re-indented into a `unittest.TestCase` wrapper, and only dependency imports
are repackaged (declared per case in `PROVENANCE.json`).

`bits_as_list` (boltons `40a7b47c6e`) was investigated and DISQUALIFIED: the
full upstream test file at the fix commit passes against the pre-fix source,
so the commit's test changes do not witness the bug.

Licenses for both upstream projects are retained verbatim from
`historical_repair_projects_v1` (boltons MIT, more-itertools MIT). This is not
a complete upstream repository and not an official benchmark.
