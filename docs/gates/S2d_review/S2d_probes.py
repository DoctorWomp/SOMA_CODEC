"""From the repository root run uv run python PATH/TO/S2d_probes.py.
Small synthetic diagnostics. The official corpus and all splits are out of scope.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from range_service import contracts
from range_service.horizon.prism import Prism

A, B, C = "anon_aaaa1", "anon_bbbb2", "anon_cccc3"

def person(who, r, b, stale=False):
    return who, r, b, stale

def packet(t, people, words=(), yaw=0.0):
    items = []
    def add(point, line=None):
        who,r,b,old = point
        o = dict(kind="VISUAL_PRESENCE", observation_id=f"obs_{t*10+len(items):06d}",
                 track_id=who, event_id=None, source_entity_id=None, value={}, range_m=r,
                 bearing_rad=round(b-yaw, 6),
                 position_estimate={"x": -r*math.sin(b), "y": 0.0, "z": -r*math.cos(b)},
                 observed_at_ms=t-1500 if old else t, expires_at_ms=t+1500 if old else t+1000,
                 quality=None if old else 0.9, validity="OCCLUDED" if old else "OBSERVED",
                 provenance="synthetic_visual_multipoint_v1")
        if line:
            o.update(kind="AUDIO_SPEECH", event_id=line[0], provenance="synthetic_acoustic_v1",
                     value=dict(text=line[1], channel="LOCAL", onset_ms=t-50))
        else:
            o["visible_parts"] = [] if old else ["HEAD","TORSO"]
            if old:
                o["validity_reason"] = "OCCLUDED_SINCE_LAST_SEEN"
        items.append(o)
    for p in people:
        add(p)
    for p,eid,text in words:
        add(p,(eid,text))
    out=dict(schema_version="1.0", observer_id="robot_r", sim_time_ms=t, based_on_tick_id=t*60//1000,
             coordinate_frame="world_meters_xyz", observations=items,
             observer_pose=dict(x=0., y=0., z=0., yaw_rad=yaw, head_yaw_rad=0., head_pitch_rad=0.))
    problems=contracts.problems("observation",out)
    if problems:
        raise ValueError(problems)
    return out

def read(*packets):
    p=Prism("robot_r")
    for x in packets:
        p.on_packet(x, {"partner":None})
    return [dict(event=r["event_id"], at=r["at_ms"], revision=r["revision"], candidate=r["candidate"],
                 other=r["other"], strength=r["strength"], basis=r["hypothesis"]["basis"],
                 support=r["hypothesis"]["supporting_evidence"]) for r in p.records]

def probes():
    a=person(A,3.,0.)
    b=person(B,3.,.9)
    x=(a,"evt_000001","Did you save a seat?")
    y=(b,"evt_000002","Did you bring the map?")
    out={}
    for turn in (0.,.9):
        # Exactly the same final pose, visual evidence and words. Prior body yaw changes.
        out[f"initial_yaw_{turn}"]=read(packet(1000,[a,b],[y],turn),
                                        packet(6000,[a,b],[x]))
    for stale in (False,True):
        friend=person(B,3.,.35,stale)
        out[f"stale_{stale}"]=read(packet(2000,[a,friend],[x]))
    out["single"]=read(packet(1000,[a],[x]))
    out["duplicate"]=read(packet(1000,[a],[x,x]))
    out["different_packets"]=read(packet(1000,[a],[x]),packet(1100,[a],[x]))
    for order in (1,-1):
        # A name gives no mapping to either anonymous track.
        bystanders=[person(B,3.,.35),person(C,3.,-.35)]
        out[f"mirror_{order}"]=read(packet(1000,[a,*bystanders[::order]],
                 [(a,x[1],"Nora, the lift is here.")]))
    for gap in (1.99,2.01,2.19):
        mate=person(B,7.,2*math.asin(gap/14.))
        src=person(A,7.,0.)
        out[f"gap_{gap}"]=read(packet(1000,[src,mate],[(src,x[1],x[2])]))
    for text in ("Robot, can you print a ticket?", "Is the robot ready?", "Can you hear me?"):
        out[text]=read(packet(1000,[a,person(B,3.,.30)],[(a,x[1],text)]))
    return out

def replay_probe():
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    from range_service.horizon import replay
    with TemporaryDirectory() as d:
        path=Path(d)
        (path/"run_manifest.json").write_text(json.dumps(dict(scenario_id="SB04_POLITE_BID")))
        actor="robot_r"
        a=person(A,3.,0.)
        h=replay.maker_for_run(path)(actor)
        p=packet(1000,[a],[(a,"evt_000001","Could you help?")])
        (path/"journal.jsonl").write_text(json.dumps(dict(kind="OBSERVATION_DELIVERED",actor_id=actor,payload=p)))
        h.on_packet(p)
        h.cut("dec_1",1000,None)
        replay.write_horizon(path,{actor:SimpleNamespace(horizon=h)})
        log=path/"horizon"/"prism.jsonl"
        assert log.read_text().strip() and "L6_prism" in h.cuts[0]["layers"]
        out={"complete":replay.replay_run(path)}
        log.rename(path/"withheld.log")
        out["missing"]=replay.replay_run(path)
        log.write_text("")
        out["empty"]=replay.replay_run(path)
        return out

if __name__=="__main__":
    print(json.dumps(dict(probes=probes(),replay=replay_probe()),indent=2,sort_keys=True))
