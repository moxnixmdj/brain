"""Grade a candidate pkg/core.py against python-frontier.md with the repo's own oracle."""
import json, pathlib, subprocess, sys, tempfile, shutil
sys.path.insert(0,"/home/user/brain")
from canonical.swe_kernel.repo_native_test_surface_v1 import test_surface

def grade(candidate_path, root=None):
    import importlib.util
    spec = importlib.util.spec_from_file_location("probe", "/home/user/brain/canonical/tools/frontier_probe_v1/spec_and_grader_v1.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    root = root or mod.make_repo()
    (root/"pkg"/"core.py").write_text(pathlib.Path(candidate_path).read_text())
    r = test_surface(root, ["tests/test_spec.py"], timeout=60)
    failed = sorted(r.get("failed") or [])
    return {"status": r["status"], "passed": 12-len(failed), "of": 12, "failed": [f"{a}::{b}" for a,b in failed]}

if __name__ == "__main__":
    print(json.dumps(grade(sys.argv[1]), indent=1))
