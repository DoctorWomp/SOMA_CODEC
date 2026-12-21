"""Exercise selection only. No external commands, loaded models or measurements."""
from pathlib import Path
import sys, io, tempfile, contextlib, json
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from tools import review_run as runner

def select(only):
    data = runner.load_checklist(Path("docs/gates/G5_S2C3_RECHECK.yaml"))
    picked = []
    def dummy(item, *args):
        picked.append(item["id"])
        return {"status":runner.PASS,"reason":None}
    with (tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()),
          patch.object(runner,"environment",return_value={"sha":"abcdef0"}),
          patch.object(runner,"check_precondition",return_value={"ok":True,"load":False}),
          patch.object(runner,"gpu_baseline_mib",return_value=(512,None)),
          patch.object(runner,"run_item",side_effect=dummy),
          patch.object(runner,"pack"),patch.object(runner,"review_md",return_value=""),
          patch.object(runner.subprocess,"run",side_effect=AssertionError("no processes"))):
        runner.run_checklist(data,only,False,Path(tmp))
    return picked

if __name__ == "__main__":
    print(json.dumps({"mock_default":select(None),"mock_narrow":select(
        ["check","old_runs","recheck_runs","escort_reread"])},indent=2))
