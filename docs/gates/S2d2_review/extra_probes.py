"""Independent public diagnostics for 51624cb. Run from the repo root. No held-out data."""
import json, sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
sys.path.insert(0,str(Path.cwd()/"docs/gates/S2d_review"))
import S2d_probes as fixture
from range_service import contracts
from range_service.horizon.prism_v1 import make_prism
def make():return make_prism("robot_r",{"rules_version":"prism_rules_v1","mode":"SHADOW"})
def check(sequence,partner=None):
    p=make()
    for pkt in sequence:
        errors=contracts.problems("observation",pkt)
        if errors: raise ValueError(errors)
        p.on_packet(pkt,{"partner":partner})
    x=p.records[-1]
    return {k:x[k] for k in ["candidate","strength","other"]}|{"basis":x["hypothesis"]["basis"]}
def extra():
    P,pack=fixture.person,fixture.packet
    A,B,C=fixture.A,fixture.B,fixture.C
    a=P(A,3.,0.)
    def q(text):return (a,"evt_000010",text)
    out={}
    for sign in (1,-1):
        b,c=P(B,3.,.4*sign),P(C,3.,-.4*sign)
        prior=pack(1000,[a,b,c],[(b,"evt_000001","Ready?"),(c,"evt_000002","Ready?")])
        msg=pack(3200,[a,b,c],[q("Let's begin.")])
        out[f"coincident_{sign}"]=check([prior,msg])
        prior["observations"].reverse()
        out[f"coincident_reordered_{sign}"]=check([prior,msg])
    # Body-local positions agree. One duplicate omits a world estimate and
    # the other has one. A second stress test uses contradictory world positions.
    b=P(B,3.,.9)
    for kind,point in [('absent',None),('inconsistent',dict(x=0.,y=0.,z=-3.))]:
        first=pack(1000,[a,b],[(b,"evt_000003","Anybody there?"),(b,"evt_000003","Anybody there?")])
        first["observations"][-1]["position_estimate"]=point
        later=pack(6000,[a,b],[q("Can you help?")])
        out[kind]=check([first,later])
        first["observations"].reverse()
        out[kind+"_reordered"]=check([first,later])
    # Selectively incomplete and inconsistent duplicate position estimates.
    # A world estimate conflicts with the polar observation and the other copy.
    far=P(B,5.,.95)
    old=pack(1000,[far],[(far,"evt_000007","Wait up."),(far,"evt_000007","Wait up.")])
    old["observations"][-1]["position_estimate"]={"x":0.,"y":0.,"z":-3.}
    now=pack(6200,[a],[q("Can you see the rack?")])
    out["conflict_far"]=check([old,now])
    old["observations"].reverse()
    out["conflict_far_reordered"]=check([old,now])
    for who in [None,A]:
        out["prior_partner_"+str(bool(who))]=check([pack(2100,[a,P(B,3.,.99)],[q("Just making a mental checklist.")])],who)
    # Two distinct pieces of speech in a single packet, plus a simultaneous copy.
    two=pack(1000,[a,b],[q("Robot, look up."),(b,"evt_000009","Time to go."),q("Robot, look up.")])
    p=make()
    p.on_packet(two,{"partner":None})
    out["two_events_with_copy"]={k:len(v) for k,v in sorted(p.reads().items())}
    return out
if __name__=="__main__":
    original=json.loads(Path("docs/gates/S2d_review/v0_probes.json").read_text(encoding="utf8"))
    now=fixture.probes()
    changed=[k for k in original["probes"] if original["probes"][k]!=now[k]]
    fixture.Prism=lambda aid:make()
    v1=fixture.probes()
    print(json.dumps(dict(v0_changed=changed,v0_replay=fixture.replay_probe(),v1_public=extra(),
        v1_recheck={k:vs[-1] for k,vs in v1.items() if k.startswith(("initial_yaw","stale","mirror"))}),indent=2))
