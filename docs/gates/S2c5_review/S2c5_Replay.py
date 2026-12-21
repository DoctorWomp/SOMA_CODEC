"""Run from the repository root with the matching trace beside this file. No Godot or models."""
from pathlib import Path
import json,math,sys
sys.path.insert(0,str(Path.cwd()))
from range_service.eval.stimulus import _cue_geometry

def verdict(e):
    # Example oracle for the *specific* SB12 guided fixture.
    # The controller supplies relative geometry, not a boolean acceptance flag.
    if not e or any(not isinstance(e.get(k),(int,float)) or not math.isfinite(e[k])
                    for k in ('moved','speed','dx','dz','yaw')):
        return 'INCONCLUSIVE'
    off=abs(math.remainder(math.atan2(-e['dx'],-e['dz'])-e['yaw'],math.tau))
    return 'PASS' if e['moved']>=1 and e['speed']>0.2 and off>=2.0 and math.hypot(e['dx'],e['dz'])<=6 else 'FAIL'

data=json.loads(Path(__file__).with_name("S2c5_Cue_Trace.json").read_text(encoding="utf-8-sig"))
cue=data["controller"]
t=cue['ms']
assert verdict(cue)=='PASS'
assert verdict(None)=='INCONCLUSIVE'
assert verdict(dict(cue,speed=0.2))=='FAIL'
assert verdict(dict(cue,moved=0.99))=='FAIL'
assert verdict(dict(cue,yaw=math.atan2(-cue['dx'],-cue['dz'])))=='FAIL'
assert verdict(dict(cue,dx=7.0))=='FAIL'
step=dict(at_s=8.0,when=dict(behind='robot_r',min_progress_m=1.0,max_m=6))
out=[]
for phase in range(6):
    journal=[dict(kind="OBSERVATION_DELIVERED",actor_id=a,payload=dict(sim_time_ms=ms,observer_pose=p))
             for tick,ms,a,p in data['frames'] if tick%6==phase]
    stamps=[e['payload']['sim_time_ms'] for e in journal if e['actor_id']=='robot_r']
    assert all(0<=at-max(v for v in stamps if v<=at)<101 for at in (8000,t-200,t,t+200))
    last=max(v for v in stamps if v<=t)
    score=_cue_geometry(journal,step,dict(sim_time_ms=t,payload=dict(reason_code="OK")),8000,'visitor_x')
    row=dict(age_ms=t-last,**score)
    assert row==data['resampled'][phase],(row,data['resampled'][phase])
    out.append((t-last,score['behind_rad'],score['status'],verdict(cue)))
print("sample_age_ms,packet_angle_rad,original_verdict,at_fire_verdict")
for row in sorted(out):
    print(*row,sep=",")
