"""Run from a clean disposable #71 project with GODOT_BIN set. This script temporarily instruments Godot. No model or rating needed."""
import os,json,math,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from tools.godot_check import _scenario_run
from range_service.eval.stimulus import _cue_geometry

p=Path("godot_app/scripts/participant/participant_controller.gd")
orig=p.read_bytes()
s=orig.decode().replace("\r\n","\n")
line="\t\t\tplay_step(step)\n\t\t\tsaid = true"
tick="\tif _started_ms < 0:"
assert s.count(line)==s.count(tick)==1 and 'CUE_X ' not in s
s=s.replace(line,'\t\t\tprint("CUE_X ", JSON.stringify({"ms":now_ms,"off":off,"moved":moved,"range":dist,"yaw":target.head_world_yaw(),"speed":Vector2(target.velocity.x,target.velocity.z).length(),"dx":to_me.x,"dz":to_me.z}))\n'+line)
s=s.replace(tick,'''\tif now_ms >= 7600 and now_ms <= 16000:
\t\tfor aid in ["robot_r","visitor_x"]:
\t\t\tvar body: Avatar = world.avatars.get(aid)
\t\t\tprint("CUE_P ", JSON.stringify([world.clock.tick,now_ms,aid,{"x":body.global_position.x,"z":body.global_position.z,"yaw_rad":body.rotation.y,"head_yaw_rad":body.head_yaw}]))
'''+tick)
with tempfile.TemporaryDirectory() as tmp:
    try:
        p.write_bytes(s.encode())
        r=_scenario_run(os.environ['GODOT_BIN'],"SB12_ESCORT_GUIDED",Path(tmp)/"cue",model="fake",mode="LIVE",viewer="closed",options={"senses":"A0","continuity":"PARTNER"},participant={"as":"visitor_x","entry":"DECLARED","script":"sb12_escort_guided.jsonl"})
        lines=(r.run_dir/"godot.log").read_text(encoding="utf-8").splitlines()
        assert r.exit_code==0 and not r.godot_errors, r.godot_errors
    finally:
        p.write_bytes(orig)
    (cue,)=[json.loads(x.split("CUE_X ")[1]) for x in lines if "CUE_X " in x]
    poses=[json.loads(x.split("CUE_P ")[1]) for x in lines if "CUE_P " in x]
    assert 8000<cue['ms']<15700 and len(poses)>900 and abs(abs(math.remainder(math.atan2(-cue["dx"],-cue["dz"])-cue["yaw"],2*math.pi))-cue['off'])<0.0001
    step=next(json.loads(x) for x in Path("godot_app/tests/fixtures/participant/sb12_escort_guided.jsonl").read_text(encoding="utf-8").splitlines() if '"behind"' in x)
    out={"controller":cue,"native":r.summary["participant"]["stimuli"]["scenario"]["checks"][0],"resampled":[]}
    for phase in range(6):
        j=[dict(kind="OBSERVATION_DELIVERED",actor_id=a,payload=dict(sim_time_ms=t,observer_pose=v)) for k,t,a,v in poses if k%6==phase]
        last=max(e['payload']['sim_time_ms'] for e in j if e['payload']['sim_time_ms']<=cue['ms'])
        score=_cue_geometry(j,step,dict(sim_time_ms=cue['ms'],payload=dict(reason_code="OK")),8000,'visitor_x')
        out['resampled'].append(dict(age_ms=cue['ms']-last,**score))
    # Small replay fixture. Save the two simulated poses covering the start and the cue.
    out['frames']=[row for row in poses if 7880<=row[1]<=8020 or cue['ms']-310<=row[1]<=cue['ms']+201]
    print(json.dumps(out,indent=2))
