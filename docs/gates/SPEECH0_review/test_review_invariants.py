"""Proposed review checks for SPEECH-0. Run via uv run python -m pytest PATH/test_review_invariants.py -q.
This is a public, external test harness. Use public_probes.py for the separate scorer diagnostic.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from range_service.eval import speech_cases as s
from range_service.speech import source, ears, control

PACE=source.Pace(min_word_ms=200,max_word_ms=200,spread=0)
def run(*lines,**kwargs):
    return s.run(s.Case("probe","public",lines,"UNSCORED",**kwargs),pace=PACE)

def test_no_identity_match_on_two_unknowns():
    assert control.Controller("Robot R",partner=None).kind(None,["stop"])!="STOP"

def test_recheck_other_voices_before_resuming():
    r=run(s.Said("A",1800,"stop"),s.Said("Y",1900,"Robot R stop"))
    assert not any(o.kind=="RESUME" and o.at_ms>=2500 for o in r.orders)
    assert not any(v.voice=="X" and v.start_ms>=2500 for v in r.sounds())

def test_rename_does_not_change_tied_decisions():
    def decisions(name):
        r=run(s.Said(name,1800,"stop"),s.Said("Y",1800,"stop"))
        return [(o.at_ms,o.kind,o.why) for o in r.orders]
    assert decisions("A")==decisions("Z")

def test_unplaced_activity_cannot_confirm_quiet():
    r=run(s.Said("Y",1800,"stop by the desk"),
          faults=({"kind":"UNPLACED","from_ms":2001,"to_ms":2900,"voice":"Y"},))
    assert not any(o.why=="ASKED_TO_STOP" and o.at_ms==2300 for o in r.orders)

def test_dont_discard_a_reply_on_a_number_alone():
    for other in ("My train leaves at three.","It is not at three."):
        r=run(s.Said("Y",500,"When does the demo start?"),s.Said("Z",2700,other),
              says=None,reply="The demo starts at three.",ready_ms=5100)
        assert not any(o.why=="ALREADY_ANSWERED" for o in r.orders)

def test_reject_or_defer_overlapping_script_lines():
    try:
        r=run(s.Said("Y",1000,"one two three four five"),s.Said("Y",1200,"hello"),says=None)
    except ValueError:
        return
    ys=[v for v in r.sounds() if v.voice=="Y"]
    assert all(a.end_ms<=b.start_ms for a,b in zip(ys,ys[1:]))

def test_cannot_change_emitted_history():
    m=source.Mouth("Y")
    n=m.say(source.plan("one two three four five",PACE),0)
    m.advance(600)
    try:
        m.cut(200,n)
    except ValueError:
        return
    m.advance(700)
    assert all(u.closed_ms>=max(v.end_ms for v in u.sounds) for u in m.done if u.sounds)

def test_matching_cut_and_end_have_equal_listener_packets():
    def trace(cut):
        room=ears.Room(["X","Y"],{"X":()})
        m=room.mouths["Y"]
        n=m.say(source.plan("hello extra" if cut else "hello",PACE),0)
        if cut:m.cut(200,n)
        return [room.step()["X"] for _ in range(12)]
    assert trace(True)==trace(False)

