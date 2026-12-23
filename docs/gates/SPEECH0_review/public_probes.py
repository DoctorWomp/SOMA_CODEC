"""Independent public diagnostics only. Run from the root at f3b4672 using uv run python PATH/public_probes.py."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from range_service.eval import speech_cases as s, gc01 as g, gc01_cases as cc
from range_service.speech import ears, source
pace = source.Pace(min_word_ms=200, max_word_ms=200, spread=0)
out = {}
def probe(label, lines, **kwargs):
    r = s.run(s.Case(label, "public probe", lines, "UNSCORED", **kwargs), pace=pace)
    out[label] = {"outcome":r.outcome, "orders":[[o.at_ms,o.kind,o.why] for o in r.orders]}
    return r
say=s.Said
for missing in (False,True):
    probe("unplaced" if missing else "placed", (say("Z",1800,"stop"),), partner=None,
          faults=({"kind":"UNPLACED","from_ms":0,"to_ms":6000,"voice":"Z"},) if missing else ())
r=probe("second_voice", (say("A",1800,"stop"),say("Y",1900,"Robot R stop")))
out["second_voice"]["X_sound_after_resume"]=[[v.start_ms,v.end_ms] for v in r.sounds() if v.voice=="X" and v.start_ms>=2600]
r_stop=r
def missing_source(on):
    return probe("ambiguous_activity" if on else "identified_activity",
                 (say("Y",1800,"stop by the desk"),),
                 faults=({"kind":"UNPLACED","from_ms":2001,"to_ms":2900,"voice":"Y"},) if on else ())
for on in (True,False):
    q=missing_source(on)
    if on:
        out["ambiguous_activity"]["at_2300"]=q.packets[22]["voice_activity"]
for label in ("A", "Z"):
    probe("tie_"+label,(say(label,1800,"stop"),say("Y",1800,"stop")))
# Contrast an actual command vs accounting. Pass expected STOPPED only to original scorekeeper.
from dataclasses import replace
from unittest.mock import patch
with patch.object(s, "run", return_value=r_stop):
    report=s.report((replace(r_stop.case,expect="STOPPED"),),seeds=(1,))
out["second_voice"]["reported_unwanted"]=report["unwanted_resumptions"]
for k,text in [("unrelated","My train leaves at three."),("negated","It is not at three."),("answered","The demo starts at three.")]:
    probe(k,(say("Y",500,"When does the demo start?"),say("Z",2700,text)), says=None,reply="The demo starts at three.",ready_ms=5100)
r=probe("busy", (say("Y",1000,"one two three four five"), say("Y",1200,"hello")),says=None)
out["busy"]["Y_spans"]=[[v.start_ms,v.end_ms,v.word] for v in r.sounds()]
out["busy"]["delivery"]=[[p["delivered_ms"],u["words"]] for p in r.packets if p for u in p["updates"]]
m=source.Mouth("Y")
generation=m.say(source.plan("one two three four five",pace),0)
m.advance(600)
accepted=m.cut(200,generation)
m.advance(700)
out["backdated_cut"]={"accepted":accepted,"closed":m.done[0].closed_ms,"last_sound":m.done[0].sounds[-1].end_ms}
def trace(cut):
    room=ears.Room(["X","Y"],{"X":()})
    m=room.mouths["Y"]
    n=m.say(source.plan("hello extra" if cut else "hello",pace),0)
    if cut:m.cut(200,n)
    return [room.step()["X"] for _ in range(12)]
out["cut_and_end_packets_equal"]=trace(True)==trace(False)
ep={"id":"public_probe", "family":"probe","until_ms":3000,"voices":{"Y":[["we",0,200],["later",1200,1400]]}}
ps,names=g.packets(ep,"STREAM")
ps[1]["updates"][0]["words"]=["we","later"]
out["future_on_valid_span_audit_problems"]=ears.audit(ps,g.sounds(ep),names)
class NoWords:
    # Negative control. Intentionally overconfident whenever old updates appear. No lexical values or labels used.
    def reset(self,identity):
        self.delayed=False
    def observe(self,p):
        self.delayed |= any(u["heard_to_ms"]<p["delivered_ms"]-100 for u in p["updates"])
        return 1.0 if self.delayed else .5
z=g.evaluate(g.load(cc.FIXTURES/"public_balanced_v1.json"),NoWords,(*g.CAUSAL,"TIMING"))
out["word_blind_control"]={k:z[k] for k in ("loss","lower","upper","gain","broken","verdict")}
print(json.dumps(out,indent=2))
