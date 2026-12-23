"""S2d2 public timing sensitivity only. Does not change the project or private verdict.
Run from repository root with repair_probes.py beside this file.
"""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from repair_probes import episodes,r,overlaps
def evaluate(arm):
 out={'arm':arm,'n_episodes':len(episodes),'late':0,'bids':0,'spoken':0,'starts_during':0,'any_overlap':0,'intentional':0,'wrong':0,'return':0,'owed':0,'episodes_with_overlap':{}}
 for e in episodes.values():
    t=r.run(e,arm)
    s=r.score(e,t)
    z=s['clear_bids_unanswered_in_time'];out['late']+=z['n'];out['bids']+=z['of']
    z=s['would_overlap_speech'];out['starts_during']+=z['n'];out['spoken']+=z['of']
    z=s['broke_in_for_somebody_who_had_not_called'];out['intentional']+=z['of'];out['wrong']+=z['n']
    z=s['owed_turn_given'];out['return']+=z['n'];out['owed']+=z['of']
    hits=overlaps(e,t)
    if hits:out['episodes_with_overlap'][e.id]=hits
    out['any_overlap']+=len(hits)
 return out
def main():
 orig=dict(r.PARAMS)
 result={'original':orig,'control':evaluate('contextual'),'grid':[]}
 try:
    for floor in (4000,5000,6000,7000):
        for wait in (2000,3000,3500,4000):
            r.PARAMS.update(long_turn_ms=floor,break_after_ms=wait)
            result['grid'].append(dict(floor_ms=floor,wait_ms=wait,**evaluate('breaks_in')))
 finally:r.PARAMS.update(orig)
 return result
if __name__=='__main__': print(json.dumps(main(),indent=2))

