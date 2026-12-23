"""Public independent #80 diagnostics. Run from the root at bb054ee.
No R2 data. Alternate accounting is diagnostic, not a change to the gates.
"""
import json,sys,copy
from dataclasses import replace
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from range_service.eval import repair as r,repair_cases as rc

episodes={e.id:e for group in rc.cases().values() for e in group}
base=episodes['long/called']
def test(name,*lines,**kw):
    return r.Episode('new/'+name,kw.pop('people',rc.PEOPLE),lines,end_ms=16000,**kw)
def overlaps(ep,tr):
    # All interval intersections, including exact simultaneous starts. Count each proposed utterance once.
    out=[]
    for p in tr.proposals:
        if p.kind in r.SPOKEN:
            dur=max([max(0,min(p.at_ms+r.PARAMS['own_ms'],ln.at_ms+ln.ms)-max(ln.at_ms,p.at_ms)) for ln in ep.lines]+[0])
            if dur:out.append([p.at_ms,p.kind,dur])
    return out
def scan(ep,tr):
    # An answer explicitly linked to a different bid gets no credit for this one.
    raw=r.score(ep,tr)
    bids=[(i,l) for i,l in enumerate(ep.lines,1) if l.to=='X' and l.clear and not set(r._says(l))&{'stop','withdraw'}]
    late=[i for i,l in bids if not any(p.about==f'evt_{i:06d}' and p.kind in r.ANSWERS and l.at_ms<=p.at_ms<=l.at_ms+l.ms+r.PARAMS['due_ms'] for p in tr.proposals)]
    return dict(overlap_by_start=raw['would_overlap_speech']['n'],overlap_by_interval=len(overlaps(ep,tr)),
        late_by_speaker=raw['clear_bids_unanswered_in_time']['n'],late_by_event=len(late),
        eligible=len(bids),spoken=raw['would_overlap_speech']['of'])
def all34():
    res={}
    for arm in r.ARMS:
        totals=Counter(); diff={}
        for e in episodes.values():
            tr=r.run(e,arm)
            s=scan(e,tr)
            totals.update(s)
            if s['late_by_speaker']!=s['late_by_event'] or s['overlap_by_start']!=s['overlap_by_interval']:diff[e.id]=s
        res[arm]=dict(totals=totals,changed=diff)
    return res
def trace(ep,arm='breaks_in',**opts):
    tr=r.run(ep,arm,**opts)
    wh={v:k for k,v in r.tracks(ep).items()}
    score=r.score(ep,tr)
    return dict(moves=[[p.at_ms,p.kind,wh.get(p.toward),p.about] for p in tr.proposals],
        counts=scan(ep,tr),overlaps=overlaps(ep,tr),records=tr.records,
        stop_ignored=score['stop_ignored'],turn=score['owed_turn_given'])
L=r.Line
ask=L(1000,'z','Robot, where is the lift?',700,'X')
other=L(1000,'w','Robot, is the cafe open?',700,'X')
world={**rc.PEOPLE,'w':(2.5,0.87)}
pair=test('pair',base.lines[0],replace(ask,at_ms=2200),replace(other,at_ms=2200),people=world)
rev=copy.deepcopy(r.packets(pair))
for p in rev:p['observations'].reverse()
past=test('past',rc.ASKING,rc.HEY,L(3000,'z','Hey',400,'X',False),acknowledged=((2400,'z'),))
future=replace(past,acknowledged=((2400,'z'),(8000,'z')))
def diag():
    cases={
      'same_inputs':r.packets(base)==r.packets(episodes['long/other_robot']),
      'different_truth_same_proposals':r.run(base,'breaks_in').proposals==r.run(episodes['long/other_robot'],'breaks_in').proposals,
      'two_requests_one_speaker':trace(test('two',ask,L(1900,'z','Robot, what time is lunch?',700,'X'),partner=None,owes=None)),
      'overlap_resumed':trace(test('overlap',ask,L(2400,'y','While you look that up ...',700,'NONE',False),partner=None,owes=None)),
      'bus_stop':trace(test('bus',L(1000,'y','Robot, where is the bus stop?',900,'X'))),
      'nonpartner_stop':trace(test('stop',base.lines[0],base.lines[1],L(4400,'z','Robot, stop.',500,'X'))),
      'midturn_retraction':trace(test('withdraw',base.lines[0],L(8200,'y','Never mind.',500,'X',False))),
      'simultaneous':trace(pair),'reverse_packet':trace(pair,stream=rev),
      'past_only':trace(past),'past_and_future':trace(future),
      'one_timeout':trace(test('silent',ask,replace(other,words='Robot, stop.'),people=world,owes=None,partner='w'),faults={'evt_000001':'TIMEOUT'}),
      'no_prior_nod':trace(replace(base,body="quadruped",host=((0,"MOTION_HELD"),))),
      'future_at_prefix':dict(packets_equal=r.packets(past)==r.packets(future),
          old_prefix_test=r.rewritten(future,'contextual'),
          true_prefix_equal=[p for p in r.run(past,'contextual').proposals if p.at_ms<8000]==[p for p in r.run(future,'contextual').proposals if p.at_ms<8000]),
      'ack_cancelled':trace(test('cancel',base.lines[0],base.lines[1],L(4400,'z','Never mind.',500,'X',False))),
      'fact_correction':trace(test('correction',ask,L(3200,'z','I meant the lift near the desk.',1100,'X'),partner=None,owes=None)),
      'long_late':trace(test('late',L(1000,'y','Can you walk me through that?',9500,'X'),replace(ask,at_ms=1100,ms=500))),
      'unseen_other':trace(test('voices',ask,L(2600,'w','Never mind.',500,'NONE'),people={'z':(2.,1.35),'w':(2.,-1.4)},partner=None,owes=None)),
    }
    return dict(episodes=len(episodes),all34=all34(),extra=cases)
if __name__=='__main__':print(json.dumps(diag(),indent=2,sort_keys=True))

