"""Read-only aggregate audit for the S2c Windows run. Requires the matching #66 repo.
From repo root use uv run python path/to/S2c_Scheduling_Audit.py BATCH_STAMP [HOST_STAMP]
Pass the rendered and escort stamp second if the scheduling item ran separately.
Default sample is 10x2, plus the two real-model runs. No raw calls, prompts, speech,
paths or individual identifiers are exported. Use only on trusted local journals.
"""
from __future__ import annotations
import collections
import copy
import json
import math
from pathlib import Path
import re
import statistics
import sys

sys.path.insert(0,str(Path.cwd()))
from range_service import contracts

def read(p):
    return json.loads(p.read_text(encoding="utf-8"))

def rows(p):
    if p.exists():
        with p.open(encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    yield json.loads(ln)

def quant(xs,q=.5):
    xs=sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return xs[math.ceil(len(xs)*q)-1] if q!=.5 else round(statistics.median(xs),3)

def audit(d):
    s=read(d/"summary.json")
    r=s["robot_calls"]
    ii=s["integrity"]
    f=s["render"]["frames"] or {}
    v=s["vram_hygiene"]
    fc=(s["render"]["frames_beside_calls"] or {}).get("robot_r",{})
    decs=list(rows(d/"sidecar/decision_records.jsonl"))
    counts=collections.Counter()
    groups=collections.defaultdict(list)
    for rec in decs:
        before=contracts.problems("decision_record",rec)
        counts.update(records=1,with_context=int(bool(rec.get("context"))),
                      invalid_records=int(bool(before)),reported_problems=len(before))
        if before:
            # Diagnostic only, never write a modified record.
            temp=copy.deepcopy(rec)
            if temp.get("context"):
                c=temp["context"]
                c["tokenizer"]=c["tokenizer"].replace("@",":")
            counts.update(invalid_after_separator_control=int(bool(contracts.problems("decision_record",temp))))
        key="R" if rec["agent_id"]=="robot_r" else rec["cognition_level"]
        for call in rec["model_calls"]:
            groups[key].append(call)
    meta=dict(valid=ii["valid"],handshake=ii["end_handshake"],
              streamed=s["conditions"]["model_stream"],guard=s["conditions"]["gpu_guard"],
              eligible=r["decisions"]-r["held_by_fn1"],fallbacks=r["fallbacks"],
              held=r["held_by_fn1"],guard_stats=s.get("gpu_guard"),record_check=dict(counts),
              focus_lost=f.get("unfocused_share"),frame_p95_ms=f.get("p95_ms"),
              max_ms=f.get("max_ms"),spikes=f.get("spikes"),
              during=fc.get("in_calls"),between=fc.get("between"),
              clock=(s["render"]["frames_beside_calls"] or {}).get("clock"),
              age_p95_ms=ii["agents"]["robot_r"]["packet_age_ms"]["p95"],
              other_mib=v["other_programs_mib"],free_at_start_mib=v["free_after_servers_mib"],
              warning=bool(v["warning"]),peak_total_mib=s["render"]["vram"].get("peak_mib"),
              gpu_busy_pct=s["render"]["vram"].get("util_pct",{}).get("p50"),
              errors=sum("ERROR:" in l for l in (d/"godot.log").read_text(encoding="utf8",errors="replace").splitlines()))
    for k in ("R","C1","C2"):
        meta[k+"_calls"]=len(groups[k])
        meta[k+"_timeouts"]=sum(c["outcome"]=="TIMEOUT" for c in groups[k])
    delivery=collections.Counter()
    for a in rows(d/"sidecar/delivery.jsonl"):
        if a["agent_id"]=="robot_r" or a["event"] not in ("DISCARDED","DROPPED"):
            continue
        delivery["dropped_before_send"]+=1
        delivery["stale_reason"]+=int("STALE" in str(a.get("reason","")).upper())
        delivery["speech"]+=int(a.get("action") in ("SAY","SPEAK"))
    meta["npc_delivery"]=dict(delivery)
    return meta,groups

def calls(cs):
    timeouts=[c for c in cs if c["outcome"]=="TIMEOUT"]
    first=[(c.get("stream") or {}).get("first_content_ms") for c in cs]
    queue=[c['timings']['queue_ms'] for c in cs]
    inclusive=[q+t for q,t in zip(queue,first) if t is not None and q is not None]
    total=[c['timings']['total_ms'] for c in cs]
    busy=sum(c['other_server_busy_ms'] or 0 for c in cs)
    return dict(calls=len(cs),timeouts=len(timeouts),
                queue_drops=sum("dropped before reaching" in (c.get("error") or "") for c in timeouts),
                stale_queue=sum("stale:" in (c.get("error") or "") for c in timeouts),
                deadline_exceeded=sum(c['timings']['total_ms']>c['deadline_ms'] for c in cs),
                total_p95_ms=None if len(timeouts)*20>len(cs) else quant(total,.95),
                queue_p50_ms=quant(queue),queue_p95_ms=quant(queue,.95),
                first_p50_ms=quant(first),first_p95_ms=quant(first,.95),
                missing_first=sum(x is None for x in first),
                timed_out_with_content=sum(((c.get("stream") or {}).get("content_chunks") or 0)>0 for c in timeouts),
                content_chunks_timeouts_p50=quant([(c.get("stream") or {}).get("content_chunks") for c in timeouts]),
                other_busy_pct=round(100*busy/sum(total),2) if sum(total) else None,
                first_with_queue_p50_ms=quant(inclusive),first_with_queue_p95_ms=quant(inclusive,.95),
                first_attempt=sum(c["attempt"]==0 for c in cs),
                valid=sum(c['outcome']=="VALID" for c in cs))

def main(stamp,host_stamp=None):
    host_stamp=host_stamp or stamp
    if not all(re.fullmatch(r"[0-9]{8}_[0-9]{6}",s) for s in (stamp,host_stamp)):
        raise ValueError("Use the checklist date_time stamp")
    batch="s2c_sched_"+stamp
    out={"by_run":[],"scheduling":{}}
    for item in ("frames_rendered","escort_after_arrival"):
        d=Path("runs")/("review_G5_S2C_"+item+"_"+host_stamp)
        out[item]=audit(d)[0]
    pooled=collections.defaultdict(list)
    for i in range(1,21):
        arm="stream" if i%2 else "stream_guard"
        d=Path("runs")/f"{batch}_{i:02}_{arm}"
        meta,g=audit(d)
        assert meta["guard"]==(arm=="stream_guard") and meta["streamed"]
        out["by_run"].append(dict(order=i,arm=arm,**meta))
        for key,cs in g.items():
            pooled[(arm,key)].extend(cs)
    for arm in ("stream","stream_guard"):
        a=[r for r in out["by_run"] if r["arm"]==arm]
        s={k:sum(r[k] for r in a) for k in ("eligible","fallbacks","held","spikes","errors","warning","valid","handshake")}
        s.update({k+"_median":quant([r[k] for r in a]) for k in ("frame_p95_ms","gpu_busy_pct")})
        for k in ("during","between"):
            s[k+"_p95_median"]=quant([(r[k] or {}).get("p95_ms") for r in a])
            s[k+"_samples"]=sum((r[k] or {}).get("frames",0) for r in a)
        for k in ("age_p95_ms","focus_lost","other_mib","free_at_start_mib","peak_total_mib","max_ms"):
            ns=[r[k] for r in a if r[k] is not None]
            s[k+"_range"]=[min(ns),max(ns)] if ns else None
        for k in ("guard_stats","record_check","npc_delivery"):
            s[k]=dict(sum((collections.Counter({t:v for t,v in (r.get(k) or {}).items() if type(v) is int}) for r in a),collections.Counter()))
        for key in ("R","C1","C2"):
            s[key]=calls(pooled[arm,key])
        out["scheduling"][arm]=s
    print(json.dumps(out,indent=2))

if __name__=="__main__":
    main(*sys.argv[1:])
