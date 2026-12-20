"""Check the escort timing claim without printing speech, IDs, paths or prompts.
From the repo root use uv run python path/to/S2c_Escort_Timing.py YYYYMMDD_HHMMSS
"""
import json
from pathlib import Path
import re
import sys

def rows(path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def audit(stamp):
    if not re.fullmatch(r"[0-9]{8}_[0-9]{6}",stamp):
        raise ValueError("Use the checklist date_time stamp")
    folder=Path("runs")/("review_G5_S2C_escort_after_arrival_"+stamp)
    summary=json.loads((folder/"summary.json").read_text(encoding="utf-8"))
    escort=summary["participant"]["escort"]
    t=escort["together_ms"]
    ends=[e["at_ms"] for e in rows(folder/"pulse.jsonl")
          if e.get("agent_id")=="robot_r" and e.get("event")=="ESCORT_END" and e.get("why")=="ARRIVED"]
    decisions={rid:r for r in rows(folder/"sidecar"/"decision_records.jsonl")
               if r["agent_id"]=="robot_r" for rid in r["action_request_ids"]}
    ticks={}
    moves=[]
    follower_lines=[]
    for e in rows(folder/"journal.jsonl"):
        ticks.setdefault(e["tick_id"],e["sim_time_ms"])
        if t is None or e["sim_time_ms"]<t:
            continue
        p=e["payload"]
        if e["kind"]=="SPEECH_EMITTED" and p.get("avatar_id")=="visitor_x":
            follower_lines.append(e["sim_time_ms"])
        if e["kind"]!="ACTION_RESOLVED" or e["actor_id"]!="robot_r":
            continue
        req=p["request"]
        if req["action"]!="MOVE_TO" or not p["result"]["executed"]:
            continue
        r=decisions.get(req["action_request_id"])
        tick=int(req["based_on_tick_id"])
        if r:
            assert tick==r["based_on_tick_id"]
        moves.append(dict(evidence_ms=ticks.get(tick),executed_ms=e["sim_time_ms"],
                          has_model_call=bool(r and r["model_calls"]),
                          triggers=r["triggers"] if r else [],
                          spans_end=any(ticks.get(tick,float("inf"))<a<=e["sim_time_ms"] for a in ends)))
    return dict(together_ms=t,rule_arrived_ms=ends,after=escort["after"],
                first_line_after_ms=escort.get("first_line_after_ms"),
                follower_speech_ms=follower_lines,executed_moves=moves)

if __name__=="__main__":
    print(json.dumps(audit(sys.argv[1]),indent=2))
