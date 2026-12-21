"""SOMA S2c4 peer review. Run from the #70 repository root.
uv run python PATH/TO/S2c4_Controls.py
Uses #70's own deterministic bench. No model, ratings window or saved-run input.
"""
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import io, json, runpy, subprocess, sys, tempfile
sys.path.insert(0, str(Path.cwd()))
from range_service.eval.utterance_labels import score_reads, matched_baseline, opportunity
from tools import rate_batch
from tools import review_run as runner

def compare():
    rows, reads = runpy.run_path("tests/test_utterance_labels.py")["_bench"]()
    pos = [r for r in rows if r['intent']=="TO_ME" and r["ambiguity"]=="CLEAR"]
    key = opportunity(pos[0])
    weaker = {**reads, key:[dict(at_ms=1120,revision=1,candidate="TO_OTHER",strength="COMMIT")]}
    def case(data, a0reads, candidate=weaker):
        a0 = matched_baseline(data,a0reads)
        z = score_reads(rows,candidate,a0)
        return dict(verdict=z["verdict"], a0_matched=z["a0"] is not None,
                    a0_miss=a0["effective_miss"], candidate_miss=z["effective_miss"],reasons=z["reasons"])
    missing = {k:v for k,v in reads.items() if k!=key}
    no_response = {**reads, key:{"absent_through_ms":5000}}
    # Identical identifiers but the *baseline* was evaluated on a different window.
    # A baseline read at 5050 is after the true 5000 deadline.
    later = [dict(r,at_ms=r["at_ms"]+100,available_ms=r["available_ms"]+100) for r in rows]
    altered = {**no_response,key:{"absent_through_ms":5100}}
    second = opportunity(pos[1])
    altered[second] = [dict(at_ms=5050,revision=1,candidate="TO_ME",strength="COMMIT")]
    for r in pos[2:]:
        altered[opportunity(r)]=[dict(at_ms=1300,revision=1,candidate="TO_ME",strength="COMMIT")]
    def mixed():
        data = [dict(r,run=None) if opportunity(r)==key else r for r in rows]
        try:
            a0=matched_baseline(data,reads)
            return score_reads(data,reads,a0)["verdict"]
        except Exception as exc:
            return type(exc).__name__
    return dict(perfect=case(rows,reads,reads),worse=case(rows,reads),partial=case(rows,missing),
                empty=case(rows,{}),valid_absence=case(rows,no_response),
                late_on_original_clock=case(rows,altered),
                same_keys_changed_clock=case(later,altered),
                mixed_missing_and_present_run=mixed())

def blind(codes, counts):
    # Check with synthetic folders and a fake viewer, never the owner's recordings.
    with tempfile.TemporaryDirectory() as tmp:
        ds=[Path(tmp)/s for s in ("fake_arm_A","fake_arm_B")]
        for d in ds: d.mkdir()
        capture=io.StringIO()
        launches=[]
        def launch(cmd, **kwargs):
            index=len(launches)
            launches.append("fake_arm_" in capture.getvalue())
            return subprocess.CompletedProcess(cmd,codes[index])
        def shares(d,rater):
            rated=counts[ds.index(d)]
            return dict(rated=rated,lines=2,up=rated,down=0,unsure=0)
        with (patch.object(rate_batch.subprocess,"run",side_effect=launch),
              patch.object(rate_batch,"shares",side_effect=shares),
              patch("range_service.console.safe_console",return_value=None),redirect_stdout(capture)):
            code=rate_batch.main([str(d) for d in ds]+["--seed","4"])
        return dict(return_code=code,windows=len(launches),names_before_last_close=any(launches),
                    names_at_exit="fake_arm_" in capture.getvalue())

def selection(only):
    # Both preconditions and the executor are simulated, including for explicit selection.
    with tempfile.TemporaryDirectory() as tmp:
        picks=[]
        def pick(it,*args):
            picks.append(it["id"])
            return {"status":runner.PASS,"reason":None}
        with (redirect_stdout(io.StringIO()),patch.object(runner,"environment",return_value={"sha":"abcdef0"}),
              patch.object(runner,"check_precondition",return_value={"ok":True,"load":False}),
              patch.object(runner,"gpu_baseline_mib",return_value=(512,None)),
              patch.object(runner,"run_item",side_effect=pick),
              patch.object(runner,"pack"),patch.object(runner,"review_md",return_value=""),
              patch.object(runner.subprocess,"run",side_effect=AssertionError("no processes"))):
            runner.run_checklist(runner.load_checklist(Path("docs/gates/G5_S2C_BUDGET.yaml")),only,False,Path(tmp))
        return picks

if __name__=="__main__":
    print(json.dumps(dict(scoring=compare(),mock_blind_complete=blind([0,0],[2,2]),
        mock_blind_viewer_error=blind([1,0],[2,2]),mock_blind_unrated=blind([0,0],[0,0]),
        mock_budget_default=selection(None),mock_budget_named=selection(["budget"])),indent=2))
