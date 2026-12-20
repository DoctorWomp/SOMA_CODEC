"""Run with uv run python path/to/S2c2_Edges.py from the reviewed repo root.
Offline, synthetic evidence only. Baseline controls and design stress cases.
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import tempfile
import runpy
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from range_service.eval.utterance_labels import score_reads
from range_service.eval.escort import escort_phases
from tools import ab_runs as ab
from tools import validate_run as vr

def panel(change=None, copies=1):
    rows=[]
    reads={}
    for i in range(10//copies):
        for prefix, intent, amb, candidate, strength in [
            ("p","TO_ME","CLEAR","TO_ME","COMMIT"),
            ("n","TO_OTHER","CLEAR","TO_OTHER","COMMIT"),
            ("a","TO_ME","AMBIGUOUS","UNKNOWN","HELD_OPEN")]:
            k=prefix+str(i)
            row=dict(scored=True, at_ms=5000, intent=intent, ambiguity=amb, event_id=k)
            rows.extend(dict(row) for _ in range(copies))
            reads[k]=[dict(candidate=candidate,strength=strength,at_ms=5100,revision=1)]
    if change:
        change(reads)
    try:
        out=score_reads(rows, reads, 0)
        return {k:out[k] for k in ("verdict","read_status","coverage","ambiguous_held_open","effective_miss")}
    except Exception as exc:
        return {"exception":type(exc).__name__}

def timing():
    def row(f,load):
        return dict(decisions=200,fallbacks=f*10,per_run=[(20,f)]*10,runs=10,calls=200,
                    total_ms_p95=2500,timeouts=0,timeout_share=0,
                    npc={"C1":{"p95_censored":False}},vram={"other_programs_mib_max":load})
    a,b=row(5,3000),row(0,500)
    a["arm"]="stream"
    b["arm"]="stream_guard"
    planned=[(arm,f"{arm}_{i}") for i in range(10) for arm in ("stream","stream_guard")]
    done={rid:Path(rid) for _,rid in planned}
    # Stub only the measurement rows. Exercise actual planner/reporting across both arms.
    with patch.object(ab, "arm_rows",return_value=[a,b]):
        result=ab.batch_record("synthetic",planned,done,{})["arms"]
    return dict(control_loaded=result["stream"]["load"]["under_load"],
                alternative=result["stream_guard"]["default_change"])

def escort():
    h=runpy.run_path("tests/test_escort_phases.py")
    events,pose,move,said=h["_j"]()
    said(1000,"visitor_x")
    move(2000,"act_first")
    for t in range(0,15001,100):
        for who in ("robot_r","visitor_x"):
            pose(t,who,5 if t>=4000 else 12,16)
    move(5000,"act_pre")
    move(7000,"act_cross")
    move(9000,"act_post")
    events.sort(key=lambda r:r["sim_time_ms"])
    pulse=[dict(agent_id="robot_r",event="ESCORT_START",at_ms=2000),
           dict(agent_id="robot_r",event="ESCORT_END",why="ARRIVED",at_ms=6000)]
    decisions=[dict(agent_id="robot_r",action_request_ids=[rid],based_on_tick_id=t,
                    triggers=["PERSON_NEAR"],model_calls=[{}])
               for rid,t in [("act_pre",270),("act_cross",330),("act_post",480)]]
    out=escort_phases(events,pulse,"robot_r","visitor_x",h["ZONE"],decisions=decisions)
    return dict(together_ms=out["together_ms"],**out["completion"])

def partial():
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td)
        # A single contract-valid example exercises the journal-only case.
        example=next(Path("contracts/examples/journal_entry/valid").glob("*.json"))
        (folder/"journal.jsonl").write_text(json.dumps(json.loads(example.read_text(encoding="utf8")))+"\n")
        n,j,problems=vr.validate(folder)
        return dict(records=n,journal=j,problems=len(problems))
def main():
    out={"positive_control":panel(),
         "missing_output":panel(lambda r:r.pop("a0")),
         "late":panel(lambda r:r['a0'][0].update(at_ms=9001)),
         "on_deadline":panel(lambda r:r['a0'][0].update(at_ms=9000)),
         "before_line":panel(lambda r:r['p0'][0].update(at_ms=100)),
         "unstamped_revision":panel(lambda r:r['p0'][0].pop("at_ms")),
         "bad_timestamp":panel(lambda r:r['p0'][0].update(at_ms="yesterday")),
         "malformed_entry":panel(lambda r:r.update(p0=[None])),
         "one_distinct_line_per_class_repeated":panel(copies=10),
         "loaded_control":timing(),"escort":escort(),"journal_only":partial()}
    print(json.dumps(out,indent=2))

if __name__=="__main__":
    main()
