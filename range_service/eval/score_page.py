"""One self-contained page that plays a conversation as lanes on a time axis (CT-0A, SPEECH-0, GC-01). No server, no network.

It is given rows that already exist and decides nothing. What lies after the playhead stays hidden unless the reader asks for it, so
the page shows a moment the way a listener met it.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>@TITLE@</title>
<style>
:root{color-scheme:light;--bg:#f6f6f4;--surface:#fff;--ink:#191919;--soft:#666;--line:#dcdcd8;--person:#257de0;--own:#f47230;--got:#00b894;--off:#666}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#101010;--surface:#191919;--ink:#efefef;--soft:#9c9c9c;--line:#333;--person:#338ced;--own:#e76624;--got:#00a888;--off:#9c9c9c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 48px}h1{font-size:22px;margin:0 0 4px}p{margin:0 0 16px;color:var(--soft);max-width:78ch}
.bar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:16px 0}
button{font:inherit;min-width:76px;padding:7px 14px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink);cursor:pointer}
button:focus-visible,input:focus-visible,summary:focus-visible{outline:2px solid var(--person);outline-offset:2px}
input[type=range]{flex:1;min-width:160px;accent-color:var(--person)}output{font-variant-numeric:tabular-nums;min-width:64px}
.says{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px 16px;margin-bottom:16px;min-height:@CAPS@px}
.says div{display:grid;grid-template-columns:150px 1fr;gap:12px;min-height:26px}.says b{font-weight:600}.says i{color:var(--soft);font-style:normal}
.board{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:8px 16px 12px;overflow:hidden}
.lane{display:grid;grid-template-columns:150px 1fr;gap:12px;align-items:center;border-top:1px solid var(--line)}.lane:first-child{border-top:0}
.lane>span{font-size:13px;color:var(--soft);overflow-wrap:anywhere}.track{position:relative;height:38px;overflow:hidden}
.m{position:absolute;top:7px;height:24px;padding:0 3px;border-radius:4px;border-left:3px solid var(--c);background:color-mix(in srgb,var(--c) 18%,var(--surface));font-size:12px;line-height:24px;white-space:nowrap;overflow:hidden;color:var(--ink)}
.m:hover{z-index:3;overflow:visible;min-width:max-content}
.person,.legacy{--c:var(--person)}.own{--c:var(--own)}.got,.act{--c:var(--got)}.off,.refused,.gap{--c:var(--off)}
.legacy,.refused,.gap{border-left-style:dashed;background:repeating-linear-gradient(45deg,color-mix(in srgb,var(--c) 20%,var(--surface)) 0 6px,var(--surface) 6px 12px)}
.later{opacity:0;pointer-events:none}.peek .later{opacity:.35;pointer-events:auto}.now{position:absolute;top:0;bottom:0;width:2px;background:var(--ink);z-index:2}
.axis .track{height:22px}.axis .track em{position:absolute;font:12px system-ui;color:var(--soft);font-style:normal;white-space:nowrap;transform:translateX(-50%)}
details{margin-top:16px}table{border-collapse:collapse;font-size:13px;margin-top:8px}td,th{padding:4px 12px 4px 0;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
.wide{overflow-x:auto}@media(max-width:640px){.lane,.says div{grid-template-columns:84px 1fr;gap:8px}}
</style></head><body><main>
<h1>@TITLE@</h1><p id="about"></p>
<div class="bar"><button id="play">Play</button><button id="back">Back 1 s</button><input id="t" type="range" min="0" step="100" aria-label="Time"><output id="clock"></output>
<label><input id="peek" type="checkbox"> Show what comes later</label></div>
<div class="says" id="says"></div><div class="board" id="board"></div>
<details><summary>The same as a table</summary><div class="wide"><table><thead><tr><th>From</th><th>To</th><th>Lane</th><th>What</th><th>Note</th></tr></thead><tbody id="rows"></tbody></table></div></details>
</main><script id="data" type="application/json">@DATA@</script><script>
const D=JSON.parse(document.getElementById('data').textContent),$=i=>document.getElementById(i),el=(n,c,t)=>{const e=document.createElement(n);if(c)e.className=c;if(t!=null)e.textContent=t;return e};
$('about').textContent=D.about||'';$('t').max=D.until_ms;let now=D.start_ms||0,timer=null,SPAN=5000;
const s=x=>(x/1000).toFixed(1)+' s';
const axis=el('div','lane axis'),at=el('div','track');axis.append(el('span','',''),at);$('board').append(axis);
const lanes=D.lanes.map(l=>{const r=el('div','lane'),t=el('div','track');r.append(el('span','',l.name),t);$('board').append(r);
 const ms=l.marks.map(m=>{const e=el('div','m '+m.kind,m.label);e.title=`${s(m.a)} to ${s(m.b)}: ${m.label}${m.tip?' ('+m.tip+')':''}`;t.append(e);return[m,e]});const n=el('div','now');t.append(n);return{t,ms,n}});
D.lanes.flatMap(l=>l.marks.map(m=>[m,l.name])).sort((a,b)=>a[0].a-b[0].a).forEach(([m,n])=>{const r=el('tr');[s(m.a),s(m.b),n,m.label,m.tip||''].forEach(x=>r.append(el('td','',x)));$('rows').append(r)});
const caps=(D.captions||[]).map(c=>{const r=el('div'),v=el('i');r.append(el('b','',c.name),v);$('says').append(r);return[c,v]});if(!caps.length)$('says').style.display='none';
function draw(){SPAN=Math.max(2500,at.clientWidth*(D.ms_per_px||5));const from=Math.max(0,Math.min(now-SPAN*.7,D.until_ms-SPAN)),pct=x=>(x-from)/SPAN*100;$('t').value=now;$('clock').textContent=s(now);
 at.replaceChildren();for(let k=Math.ceil(from/1000);k*1000<=from+SPAN;k++){if(pct(k*1000)<3||pct(k*1000)>97)continue;const e=el('em','',k+' s');e.style.left=pct(k*1000)+'%';at.append(e)}
 for(const l of lanes){l.n.style.left=pct(now)+'%';for(const[m,e]of l.ms){e.style.left=pct(m.a)+'%';e.style.width='calc('+Math.max(0,($('peek').checked?m.b:Math.min(m.b,now))-m.a)/SPAN*100+'% - 2px)';e.classList.toggle('later',m.a>=now);e.textContent=m.word&&m.b>now&&!$('peek').checked?'':m.label}}
 for(const[c,v]of caps){let x='';for(const k of c.steps)if(k.t<=now)x=k.text;v.textContent=x}}
const stop=()=>{clearInterval(timer);timer=null;$('play').textContent='Play'};
$('play').onclick=()=>{if(timer)return stop();if(now>=D.until_ms)now=0;$('play').textContent='Pause';timer=setInterval(()=>{now+=100;if(now>=D.until_ms){now=D.until_ms;stop()}draw()},100)};
$('back').onclick=()=>{now=Math.max(0,now-1000);draw()};$('t').oninput=e=>{now=+e.target.value;draw()};$('peek').onchange=e=>{$('board').classList.toggle('peek',e.target.checked);draw()};onresize=draw;draw();
</script></body></html>
"""


def render(page: dict[str, Any]) -> str:
    """``page``: title, about, until_ms, lanes [{name, marks [{a, b, kind, label, tip}]}], captions [{name, steps [{t, text}]}]."""
    data = json.dumps(page, ensure_ascii=False).replace("<", "\\u003c")          # words are data: they can never close the script
    return (PAGE.replace("@TITLE@", html.escape(page["title"])).replace("@CAPS@", str(26 * len(page.get("captions") or []) + 26))
            .replace("@DATA@", data))


def write(page: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(page), encoding="utf-8")
    return path
