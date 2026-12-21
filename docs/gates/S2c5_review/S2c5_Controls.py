"""Noninteractive probes for #71. Run from the repository root. No archived runs needed."""
import io, json, runpy, subprocess, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path.cwd()))
from range_service.eval.utterance_labels import opportunity, score_reads, matched_baseline
from tools import rate_batch as rb

def check():
    rows,reads=runpy.run_path("tests/test_utterance_labels.py")["_bench"]()
    key=opportunity(next(r for r in rows if r["intent"]=="TO_ME" and r["ambiguity"]=="CLEAR"))
    alt={**reads,key:[dict(at_ms=1120,revision=1,candidate="TO_OTHER",strength="COMMIT")]}
    a0=matched_baseline(rows,reads)
    results={}
    def verdict(name,data,read,base):
        try:
            z=score_reads(data,read,base)
            results[name]=[z["verdict"],z["reasons"]]
        except Exception as e:
            results[name]=type(e).__name__+str(e)
    verdict("perfect",rows,reads,a0)
    verdict("worse",rows,alt,a0)
    for field in ("available_ms","at_ms"):
        data=[{**r,field:r[field]+1} if opportunity(r)==key else r for r in rows]
        verdict("shift_1ms_"+field,data,reads,a0)
    for field in ("run","observer","event_id"):
        data=[{k:v for k,v in r.items() if k!=field} if opportunity(r)==key else r for r in rows]
        verdict("missing_"+field,data,reads,a0)
    verdict("stale_summary",rows,alt,{**a0,"effective_miss":0.1})
    verdict("missing_summary",rows,alt,{k:v for k,v in a0.items() if k!="effective_miss"})
    with tempfile.TemporaryDirectory() as td:
        runs=[Path(td)/n for n in ["arm_A","arm_B"]]
        for d in runs: d.mkdir()
        with patch("range_service.console.safe_console"),patch.object(rb,"shares",return_value=dict(lines=2,rated=2,up=2,down=0,unsure=0)),patch.object(rb.subprocess,"run",return_value=subprocess.CompletedProcess([],0)):
            for name,opts in [("locked",[]),("skip_after_locked",["--skip","1"])]:
                buf=io.StringIO()
                with redirect_stdout(buf):
                    ret=rb.main(list(map(str,runs))+opts)
                state=json.loads(rb.batch_file(runs,"owner").read_text())
                results[name]=dict(exit=ret,final=state["final"],skipped=state["skipped"],key="Key (" in buf.getvalue())
    return results
if __name__=="__main__": print(json.dumps(check(),indent=2))
