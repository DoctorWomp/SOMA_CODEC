"""Counterfactual SB-15 observer test. Run from the reviewed repo root.
Windows: set GODOT_BIN to the Godot executable, then uv run python path/to/this.py.
Copies a small subset into a new temporary directory. Does not edit the original.
Compares complete A0 observation payloads and prompt content, not wall time.
"""
from __future__ import annotations
import collections
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import yaml


def loads(f):
    return [json.loads(l) for l in f.read_text(encoding='utf-8').splitlines() if l.strip()]


def test():
    with tempfile.TemporaryDirectory(prefix="soma_sb15_pair_") as name:
        work = Path(name)
        for k in ("configs", "contracts", "range_service", "godot_app", "tools"):
            shutil.copytree(Path.cwd()/k, work/k, ignore=shutil.ignore_patterns("__pycache__", ".godot", "*.pyc", "*.local.yaml"))
        for k in ("pyproject.toml", ".python-version", "uv.lock"):
            shutil.copyfile(Path.cwd()/k,work/k)
        def run(*args):
            p=subprocess.run(args,cwd=work, capture_output=True, encoding="utf-8",errors="replace", timeout=300)
            if p.returncode:
                raise RuntimeError(f"{args[0]} exited {p.returncode}: {p.stdout[-450:]} {p.stderr[-450:]}")
        sc="SB15_ADDRESSEE_CASES"
        path=work/f"configs/scenarios/{sc}.yaml"
        scenario=yaml.safe_load(path.read_text(encoding="utf-8"))
        def arm(turn,target):
            # Same prehistory through t=45 s. Toggle only the turn target
            # and explicit addressee of the FIRST matched question.
            for e in scenario["events"]:
                if e["at_tick"]==450: e["args"]["target"]=turn
                if e["at_tick"]==470: e["args"]["to"]=target
            path.write_text(yaml.safe_dump(scenario,sort_keys=False),encoding="utf-8")
            run(sys.executable,"tools/export_godot_data.py")
            run(sys.executable,"tools/run_scenario.py",sc,"--model","fake","--senses","a0","--out",str(work/"runs"/(turn+"_"+target)))
            folder=work/"runs"/(turn+"_"+target)
            summary=json.loads((folder/"summary.json").read_text(encoding="utf-8"))
            assert summary["integrity"]["valid"]
            side=folder/"sidecar"
            obs=[e["payload"] for e in loads(side/"sidecar_received.jsonl")
                 if e["type"]=="world.observation" and e["payload"]["observer_id"]=="robot_r"
                 and e["sim_time_ms"]<54000]
            prompts=[e["prompt"] for e in loads(side/"prompts.jsonl") if e.get("agent_id","robot_r")=="robot_r"]
            # Confirm that the intended change actually occurred in the world.
            world=loads(folder/"journal.jsonl")
            used=[e["payload"].get("addressee_id") for e in world if 46900<=e["sim_time_ms"]<48000 and e['kind']=='SPEECH_EMITTED'
                  and e["payload"].get("avatar_id")=="visitor_x" and e["payload"].get("text")]
            assert target in used, (target,len(used))
            line=next(e["args"]["text"] for e in scenario["events"] if e["at_tick"]==470)
            assert line and any(line in json.dumps(p) for p in obs if 46900<=p['sim_time_ms']<=49000)
            assert prompts and obs and len([p for p in obs if 47000<=p['sim_time_ms']<48000])>0
            snapshots = loads(folder/"horizon"/"cuts.jsonl")
            cuts = [(c['t0_ms'],c['layers']) for c in snapshots if c['agent_id']=='robot_r' and 45000<=c['t0_ms']<54000]
            return obs,prompts,cuts
        cases = {key:arm(*key) for key in [("robot_r","robot_r"),("visitor_y","robot_r"),("robot_r","visitor_y"),("visitor_y","visitor_y")]}
        def compare(a,b,key=""):
            if a==b: return
            if isinstance(a,dict) and isinstance(b,dict):
                for k in sorted(set(a)|set(b)):
                    yield from compare(a.get(k),b.get(k),key+"."+k)
            elif isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
                for m,n in zip(a,b):
                    yield from compare(m,n,key+"[]")
            else:
                yield key
        x,px,hx=cases[("robot_r","robot_r")]
        results={}
        for label,key in [('turn_only',('visitor_y','robot_r')),('address_only',('robot_r','visitor_y')),('both',('visitor_y','visitor_y'))]:
            y,py,hy=cases[key]
            diffs=[i for i,(a,b) in enumerate(zip(x,y)) if a!=b]
            fields=collections.Counter(k for i in diffs for k in compare(x[i], y[i]))
            projection_fields=collections.Counter(k for k in compare(hx[0][1],hy[0][1]) if 'anon_' not in k) if hx and hy else {}
            results[label]=dict(leaf_diffs=dict(fields),cuts_equal=hx==hy,projection_fields=dict(projection_fields),
                decisions=[h[0] for h in hx],packet_count=[len(x),len(y)],different_payloads=len(diffs),
                first_diff_ms=x[diffs[0]]["sim_time_ms"] if diffs else None,all_packets_equal=x==y,
                prompt_counts=[len(px),len(py)],all_prompts_equal=px==py)
        print(json.dumps(results,indent=2))

if __name__=="__main__":
    test()
