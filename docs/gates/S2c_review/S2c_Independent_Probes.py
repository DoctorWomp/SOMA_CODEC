"""Independent Sprint 2c diagnostics for SOMA_CODEC 847ff4b.
Run from repo root with uv run python path/to/S2c_Independent_Probes.py.
Only synthetic rows, fake timing records and checklist definitions are used.
These are diagnostic counterexamples and proposed acceptance boundaries.
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import tempfile
import yaml

sys.path.insert(0, str(Path.cwd()))
from range_service.eval.utterance_labels import score_reads
from range_service.eval.run_report import frames_beside_calls
from tools.ab_runs import difference_interval, default_change_evidence

def row(key, intent, ambiguity="CLEAR"):
    return dict(event_id=key, intent=intent, ambiguity=ambiguity, scored=True)

def main():
    out = {}
    cases = [row("p", "TO_ME"), row("n","TO_OTHER"), row("a","TO_ME","AMBIGUOUS")]
    reads = {"p":("TO_ME","COMMIT"), "n":("TO_OTHER","COMMIT"), "a":("UNKNOWN","HELD_OPEN")}
    out["control_correct"] = score_reads(cases, reads, 0)
    out["no_output"] = score_reads(cases, {}, 0)
    out["explicit_abstention"] = score_reads(cases,{r["event_id"]:("UNKNOWN","UNKNOWN") for r in cases},0)
    out["one_negative_only"] = score_reads([cases[1]], reads, 0)
    out["intent_known_ambiguity_unrated"] = score_reads([row("p","TO_ME",None)],reads,0)
    out["missing_ambiguous_result"] = score_reads(cases, {k:v for k,v in reads.items() if k!="a"},0)
    # A valid frame timeline with a call completely outside it. There is no in-call sample.
    with tempfile.TemporaryDirectory() as tmp:
        base=1_800_000_000_000
        f=Path(tmp)/"frames.json"
        f.write_text(json.dumps({"frame_ms":[20]*501,"frame_unix_ms":[base+20*i for i in range(501)]}))
        def trial(offset):
            call={"wall":{"started_unix_ms":base+offset,"ended_unix_ms":base+offset+1000}}
            return frames_beside_calls(f,[{"agent_id":"robot_r","model_calls":[call]}])
        out["overlap_control"]=trial(6000)
        out["no_overlap"]=trial(12000)
    spec=yaml.safe_load(Path("docs/gates/G5_S2C_CHECKLIST.yaml").read_text(encoding="utf-8"))
    item=next(i for i in spec["items"] if i["id"]=="frames_rendered")
    out["frame_prereqs"]=item['requires']
    out["frame_checks"]=item['accept']
    # An unequivocal regression. A two-sided difference is useful, but its direction matters.
    c=difference_interval([(20,1)]*10,[(20,6)]*10)
    out["worse_arm_vs_control"]={"difference":c,"default_change":default_change_evidence(True,False,True,c)}
    print(json.dumps(out,indent=2,sort_keys=True))

if __name__ == "__main__":
    main()
