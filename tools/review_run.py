"""Run an owner checklist end to end and pack what a reviewer needs (G5 sprint 2a, S2-8).

    uv run python tools/review_run.py docs/gates/G5_S2A_CHECKLIST.yaml            # every AUTO item
    uv run python tools/review_run.py CHECKLIST.yaml --only escort_guided_a0       # one item (repeatable)
    uv run python tools/review_run.py CHECKLIST.yaml --allow-load                  # under GPU load: timing PROVISIONAL
    uv run python tools/review_run.py CHECKLIST.yaml --list | --dry-run

A checklist is YAML (contract in this docstring, checked on load):

    checklist_id: G5_S2A            # letters, digits, _
    title: ...
    reviewed_sha: 0123abc           # the build under review: main must contain it (precondition at_sha)
    preconditions:                  # named; an item lists the ones it requires
      NAME: {kind: git_contains | git_clean | godot_found | display | command_ok | gpu_baseline, ...}
    items:
      - id: NAME
        kind: AUTO | OWNER
        title: ...
        requires: [PRECONDITION, ...]
        command: [argv, ...]        # AUTO. Placeholders: {python} {run_dir} {stamp} {review_dir} {repo}
        run: true                   # the command writes a run folder at {run_dir}; criteria read its summary.json
        timeout_s: 1800
        timing: true                # a timing result: PROVISIONAL when run under GPU load (--allow-load)
        opt_in: true                # runs only when named with --only (an experiment awaiting the owner, S2c3)
        then: [[argv, ...], ...]    # commands run afterwards with the same placeholders (S2c)
        accept:   [CRITERION, ...]  # all must hold for PASS (a run item also needs its summary.json)
        inconclusive_if: [CRITERION, ...]   # any holding makes the item INCONCLUSIVE (the stimulus never came)
        report:   [dotted.path, ...]        # values copied into results.json (numbers and short codes only)
        report_from: results/ab/X.json      # report from this typed file instead of the run's summary.json
        collect:  [glob, ...]       # files (relative to the repo) copied into the evidence, privacy-filtered
        look_for: ...               # OWNER: what the person checks

    CRITERION: {exit: 0} | {path: a.b.c, eq|ne|in|lt|le|gt|ge: VALUE} | {path: a.b, exists: true}
             | {prompts_with: TEXT, agent: robot_r, eq|le|ge|in: N}   # counts the agent's prompts in the run
                                                                       # folder holding TEXT; only the count leaves

Statuses: **PASS**, **FAIL**, **INCONCLUSIVE** (the item ran, but what it tests did not happen),
**BLOCKED** (a precondition failed; the item did not run, and says why), **NOT RUN** (left out by --only, or
an OWNER item). A timing item run under load keeps its status and carries ``provisional: true`` with the GPU
baseline it ran against (owner, 2026-12-19): functional results are not affected by load, timing verdicts are.

Writes ``review/<checklist_id>_<sha7>_<stamp>/``: ``results.json``, ``environment.json``, ``REVIEW.md``,
``evidence/<item>/`` and ``review_package.zip``. **Nothing private leaves**: no prompts, transcripts, speech,
memory or ``horizon/``; evidence files pass a privacy filter (track ids and long strings redacted, private keys
dropped, private file names refused) before they are packed. Run folders stay under ``runs/``, local.

Exit code: 0 when no AUTO item is FAIL or BLOCKED, 1 otherwise, 2 for a bad checklist.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parent.parent
PASS, FAIL, INCONCLUSIVE, BLOCKED, NOT_RUN = "PASS", "FAIL", "INCONCLUSIVE", "BLOCKED", "NOT RUN"
ID = re.compile(r"^[A-Za-z0-9_]{1,64}$")
PRECONDITION_KINDS = ("git_contains", "git_clean", "godot_found", "display", "command_ok", "gpu_baseline", "llama_ready")
OPS = ("eq", "ne", "in", "lt", "le", "gt", "ge", "exists")
TRACK = re.compile(r"\banon_[a-z0-9]{4,32}\b")
# The Sprint 2a Windows review: a string leaves only as a single code-like token (no spaces, no slashes, not a
# track id); anything else is withheld. Absolute paths (Windows or POSIX) are scrubbed from the runner's own text.
TOKEN = re.compile(r"^[A-Za-z0-9_.:+\-]{0,64}$")
ABS_PATH = re.compile(r"([A-Za-z]:[\\/][^\s\"']*|(?<![\w.])/(?:home|Users|root|tmp|mnt|var|private)/[^\s\"']*)")
WITHHELD = "<withheld>"
BASELINE_LIMIT_MIB = 1024          # the clean-baseline limit for timing (S2-5's checklists)
PACKED = ("results.json", "environment.json", "REVIEW.md")
PRIVATE_KEYS = {"line", "reply", "text", "prompt", "prompts", "words", "transcript", "memory", "raw", "answer", "said"}
PRIVATE_NAMES = ("prompts", "transcript", "agent_memory", "horizon", "sidecar_received", "sidecar_sent",
                 "journal", "decision_records", "cuts", "inputs", "ratings")
MAX_STR = 160
LOG_LINES = 40


class ChecklistError(ValueError):
    pass


# ---------- loading ----------

def load_checklist(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        raise ChecklistError(f"{path}: " + "; ".join(problems[:5]))
    return data


def validate(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return ["not a mapping"]
    out = []
    for key in ("checklist_id", "title", "items"):
        if key not in data:
            out.append(f"missing {key}")
    if out:
        return out
    if not ID.match(str(data["checklist_id"])):
        out.append("checklist_id must be letters, digits and _")
    pre = data.get("preconditions") or {}
    for name, p in pre.items():
        if not isinstance(p, dict) or p.get("kind") not in PRECONDITION_KINDS:
            out.append(f"precondition {name}: kind must be one of {PRECONDITION_KINDS}")
    seen = set()
    for i, it in enumerate(data["items"]):
        where = f"item {i} ({it.get('id', '?')})"
        if not ID.match(str(it.get("id", ""))) or it["id"] in seen:
            out.append(f"{where}: id missing, malformed or repeated")
        seen.add(it.get("id"))
        if it.get("kind") not in ("AUTO", "OWNER"):
            out.append(f"{where}: kind must be AUTO or OWNER")
        for r in it.get("requires") or []:
            if r not in pre:
                out.append(f"{where}: requires unknown precondition {r}")
        if it.get("kind") == "AUTO":
            if not isinstance(it.get("command"), list) or not it["command"]:
                out.append(f"{where}: an AUTO item needs a command (a list)")
            for c in (it.get("accept") or []) + (it.get("inconclusive_if") or []):
                out += [f"{where}: {x}" for x in _criterion_problems(c)]
            if not it.get("accept"):
                out.append(f"{where}: an AUTO item needs accept criteria")
            if "opt_in" in it and not isinstance(it["opt_in"], bool):
                out.append(f"{where}: opt_in must be true or false")
            then = it.get("then") or []
            if not isinstance(then, list) or any(not isinstance(c, list) or not c for c in then):
                out.append(f"{where}: then is a list of commands (each a list)")
    return out


def _criterion_problems(c: Any) -> list[str]:
    if not isinstance(c, dict):
        return ["a criterion is a mapping"]
    if "exit" in c:
        return [] if isinstance(c["exit"], int) else ["exit needs an integer"]
    if "path" not in c and "prompts_with" not in c:
        return ["a criterion needs exit, path or prompts_with"]
    if not any(op in c for op in OPS):
        return [f"a criterion needs one of {OPS}"]
    return []


# ---------- the environment and preconditions ----------

def _git(*args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def gpu_baseline_mib() -> tuple[int | None, str | None]:
    """GPU memory in use now (before any of this checklist's runs), or None with the reason."""
    from range_service.eval.bakeoff import gpu_memory_mib   # noqa: PLC0415
    used, _total, why = gpu_memory_mib()
    return used, why


def gpu_processes() -> list[str]:
    """Names (not paths, not ids) of the programs holding GPU memory, if nvidia-smi can say."""
    exe = shutil.which("nvidia-smi")
    if exe is None:
        return []
    try:
        out = subprocess.run([exe, "--query-compute-apps=process_name", "--format=csv,noheader"], capture_output=True,
                             text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return sorted({Path(x.strip()).name for x in out.splitlines() if x.strip()})


def environment() -> dict[str, Any]:
    from tools.godot_check import find_godot   # noqa: PLC0415
    code, sha = _git("rev-parse", "HEAD")
    _, dirty = _git("status", "--porcelain", "--untracked-files=no")
    godot = find_godot()
    gv = None
    if godot:
        try:
            gv = subprocess.run([godot, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()[:80]
        except (OSError, subprocess.TimeoutExpired):
            gv = None
    from range_service.eval.bakeoff import gpu_memory_mib   # noqa: PLC0415
    used, total, why = gpu_memory_mib()
    gpu_name = None
    if shutil.which("nvidia-smi"):
        try:
            gpu_name = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                                      capture_output=True, text=True, timeout=20).stdout.strip().splitlines()[0][:120]
        except (OSError, subprocess.TimeoutExpired, IndexError):
            gpu_name = None
    from range_service.horizon.lanes import cpu_clock   # noqa: PLC0415
    return {"sha": sha if code == 0 else None, "dirty": bool(dirty), "os": platform.platform(),
            "python": platform.python_version(), "godot": gv, "gpu": gpu_name,
            "gpu_used_mib": used, "gpu_total_mib": total, "gpu_note": why, "gpu_processes": gpu_processes(),
            "cpu_clock": cpu_clock()}


def llama_missing(labels: list[str]) -> str | None:
    """Why real-model items cannot run here (the pinned llama-server, or a model file), or None.
    (install_llama.py --check and models.py plan report, but exit 0 either way.)"""
    from range_service.models.registry import Registry, load_catalog   # noqa: PLC0415
    from tools.install_llama import installed_binary   # noqa: PLC0415
    if installed_binary() is None:
        return "the pinned llama-server is not installed (tools/install_llama.py)"
    catalog = load_catalog()
    registry = Registry.load()
    for label in labels:
        entry = next((e for e in catalog["models"] if e["label"] == label), None)
        found = registry.find(entry["id"]) if entry else None
        if found is None or not Path(found["path"]).is_file():
            return f"model {label} not on this machine (tools/models.py plan)"
    return None


def _end_tree(p: subprocess.Popen) -> None:
    """End a command and everything it started (``uv run python`` is two processes)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        p.kill()
        p.wait(timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass


def run_bounded(cmd: list[str], timeout_s: int) -> tuple[int | None, str]:
    """(exit code, output); the code is None when it could not start or ran past its limit (the output says which).

    The limit holds for the whole command (FN-34). ``subprocess.run`` ends only the direct child and then, on Windows,
    reads its pipe with no limit until a grandchild that still holds it exits. So: output to a file, never a pipe, and
    at the limit the whole tree ends."""
    with tempfile.TemporaryFile() as log:
        try:
            p = subprocess.Popen(cmd, cwd=REPO, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=os.name != "nt")
        except OSError as exc:
            return None, f"could not start: {exc}\n"
        note, code = "", None
        try:
            code = p.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            _end_tree(p)
            note = f"timed out after {timeout_s} s\n"
        except BaseException:                     # Ctrl+C: leave nothing running
            _end_tree(p)
            raise
        log.seek(0)
        return code, log.read().decode("utf-8", "replace").replace("\r\n", "\n") + note


def check_precondition(name: str, p: dict[str, Any], allow_load: bool, cache: dict[str, Any]) -> dict[str, Any]:
    """{"ok": bool, "why": str, "load": bool} for one precondition (cached per run of the checklist)."""
    if name in cache:
        return cache[name]
    kind = p["kind"]
    res: dict[str, Any] = {"ok": True, "why": "", "load": False}
    if kind == "git_contains":
        sha = str(p.get("sha", ""))
        code, _ = _git("merge-base", "--is-ancestor", sha, "HEAD")
        res = {"ok": code == 0, "why": "" if code == 0 else f"HEAD does not contain {sha}", "load": False}
    elif kind == "git_clean":
        _, out = _git("status", "--porcelain", "--untracked-files=no")
        res = {"ok": not out, "why": "" if not out else "tracked files are modified", "load": False}
    elif kind == "godot_found":
        from tools.godot_check import find_godot   # noqa: PLC0415
        ok = find_godot() is not None
        res = {"ok": ok, "why": "" if ok else "Godot not found (GODOT_BIN)", "load": False}
    elif kind == "display":
        ok = os.name == "nt" or sys.platform == "darwin" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
        res = {"ok": ok, "why": "" if ok else "no display: a windowed item cannot run here", "load": False}
    elif kind == "command_ok":
        cmd = [_fill(str(x), {}) for x in p.get("command") or []]
        absent = [x for x in cmd if x.endswith(".py") and not (REPO / x).is_file()]
        if absent:                                # a file this branch does not have is not a refused socket (Codex's review of #84)
            res = {"ok": False, "why": f"this checkout has no {', '.join(absent)}: '{p.get('what', name)}' was not tested", "load": False}
        else:
            code, out = run_bounded(cmd, int(p.get("timeout_s", 300)))
            how = f"exit {code}" if code is not None else out.strip().splitlines()[-1]
            res = {"ok": code == 0, "why": "" if code == 0 else f"{p.get('what', ' '.join(cmd))} failed ({how})", "load": False}
    elif kind == "llama_ready":
        why = llama_missing([str(x) for x in p.get("models") or ["F3", "N3"]])
        res = {"ok": not why, "why": why or "", "load": False}
    elif kind == "gpu_baseline":
        used, why = gpu_baseline_mib()
        limit = int(p.get("max_mib", 1024))
        if used is None:
            res = {"ok": False, "why": f"GPU baseline unknown: {why}", "load": False}
        elif used <= limit:
            res = {"ok": True, "why": f"GPU baseline {used} MiB", "load": False, "baseline_mib": used}
        elif allow_load:
            res = {"ok": True, "why": f"GPU baseline {used} MiB > {limit} (run with --allow-load: timing PROVISIONAL)",
                   "load": True, "baseline_mib": used}
        else:
            res = {"ok": False, "why": f"GPU baseline {used} MiB > {limit}: close what holds it, or --allow-load",
                   "load": False, "baseline_mib": used}
    cache[name] = res
    return res


# ---------- criteria ----------

def lookup(obj: Any, path: str) -> tuple[bool, Any]:
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return False, None
    return True, cur


def _compare(value: Any, c: dict[str, Any]) -> bool:
    for op in OPS:
        if op not in c:
            continue
        want = c[op]
        try:
            return {"eq": lambda: value == want, "ne": lambda: value != want, "in": lambda: value in want,
                    "lt": lambda: value < want, "le": lambda: value <= want, "gt": lambda: value > want,
                    "ge": lambda: value >= want, "exists": lambda: True}[op]()
        except TypeError:
            return False
    return False


def count_prompts(run_dir: Path, agent: str, text: str) -> int | None:
    """How many of ``agent``'s prompts in the run hold ``text`` (case-insensitive). Only the count leaves."""
    path = run_dir / "sidecar" / "prompts.jsonl"
    if not path.is_file():
        return None
    n = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if str(row.get("decision_id", "")).startswith(f"dec_{agent}_") and text.lower() in str(row.get("prompt", "")).lower():
                n += 1
    return n


def evaluate(c: dict[str, Any], exit_code: int | None, summary: dict[str, Any] | None,
             run_dir: Path | None) -> tuple[bool, Any, str]:
    """(holds, the value read, a short description)."""
    if "exit" in c:
        return exit_code == c["exit"], exit_code, f"exit == {c['exit']}"
    if "prompts_with" in c:
        n = count_prompts(run_dir, str(c.get("agent", "robot_r")), str(c["prompts_with"])) if run_dir else None
        op = next(o for o in OPS if o in c)
        return (n is not None and _compare(n, c)), n, f"{c.get('agent', 'robot_r')} prompts with the cue {op} {c[op]}"
    found, value = lookup(summary or {}, c["path"])
    op = next(o for o in OPS if o in c)
    if op == "exists":
        return found == bool(c["exists"]), found, f"{c['path']} exists"
    return found and _compare(value, c), value if found else None, f"{c['path']} {op} {c[op]}"


# ---------- privacy ----------

# The S2b Windows review: a single unfamiliar word passed the token check. A string now leaves only when it is one
# of these enumerated values (or a cast id from configs/scenarios, or a resolution); anything else is withheld,
# visibly, so a reviewer who needs a new code extends this list in a reviewed commit. Keys must look like a field
# name. The run's own summary stays local (facts.json is no longer written into evidence/).
EXPORT_VALUES = frozenset("""
PASS FAIL INCONCLUSIVE BLOCKED NOT_RUN PROVISIONAL HOLD NO_OPPORTUNITY RESOLVED UNRESOLVED OK MISSING
MET NOT_MET NOT_MET_CENSORED BORDERLINE_MET BORDERLINE_NOT_MET INCOMPLETE UNKNOWN
UNDER_LOAD LOAD_UNKNOWN SAMPLE_TOO_SMALL NO_COMPARISON COMPARISON_INCONCLUSIVE
NO_CONTENT_YET CONTENT_STARTED PREFILL_BOUND GENERATION_BOUND TIMEOUT_AT_MODEL TIMEOUT_IN_QUEUE
first_ask follow_up pulse_review wake other
KEEP NOT_KEPT CLEARED NOT_THE_PARTNER IDENTITY_UNCERTAIN NOT_FACING NO_RECENT_EXCHANGE COMPETING_SPEAKER TIMEOUT
PARTNER_CHANGE PARTNER_LEFT CONVERSATION_ENDED INTERACTION_ENDED
CHOSEN GUIDED HOST SURVEY RETURN_TO_POST ESCORT_GO ESCORT_START ESCORT_WAIT ESCORT_END ESCORT_LOOK_BACK ESCORT_RESUME
ARRIVED RULE_ARRIVED TOGETHER BEFORE CROSSING AFTER UNLINKED FOCUSED UNFOCUSED BETTER WORSE UNCLEAR WORSE_THAN_CONTROL D87_NOT_MET D87_UNKNOWN NPC_COST
TO_ME TO_OTHER TO_GROUP NOT_A_BID AMBIGUOUS CLEAR AUTHORED EXPLICIT UNLABELLED CONFLICT
SPEAK MOVE_TO YIELD TURN_TO GESTURE WAVE
perf_counter process_time thread_time monotonic time
v0 v1 drop reassociate partner off on default stream npc_none deadline_probe tail guard stream_guard
budget_200 budget_120 budget_90 WALL SIM_ESTIMATE FIRING_TICK PACKETS_LEGACY
""".split())
RESOLUTION = re.compile(r"^\d{3,5}x\d{3,5}$")
CODED = re.compile(r"^ESCORT_[A-Z_]{2,24}(:[A-Z_]{2,32})?$")   # escort events with their reason code
FIELD = re.compile(r"^[A-Za-z][A-Za-z0-9_.:]{0,47}$")


def _cast_ids() -> frozenset[str]:
    ids: set[str] = set()
    for f in sorted((REPO / "configs" / "scenarios").glob("*.yaml")):
        try:
            ids |= set(((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("cast") or {}).keys())
        except (OSError, yaml.YAMLError):
            continue
    return frozenset(i for i in ids if isinstance(i, str))


CAST_IDS = _cast_ids()


def exportable(s: str) -> bool:
    return s in EXPORT_VALUES or s in CAST_IDS or bool(RESOLUTION.match(s)) or bool(CODED.match(s))


def typed(obj: Any) -> Any:
    """What may leave: numbers, booleans, nulls, and strings from the enumerated values (exportable); every other
    string is withheld; private keys, keys that do not look like a field name and track ids are dropped."""
    if isinstance(obj, dict):
        return {str(k): typed(v) for k, v in obj.items()
                if str(k).lower() not in PRIVATE_KEYS and str(k).lower() != "what" and FIELD.match(str(k))
                and not TRACK.search(str(k))}
    if isinstance(obj, (list, tuple)):
        return [typed(v) for v in obj]
    if obj is None or isinstance(obj, (bool, int, float)):
        return obj
    s = str(obj)
    return s if exportable(s) and not TRACK.search(s) else WITHHELD


def scrub(text: str) -> str:
    """The runner's own words (reasons, environment) with any absolute path and track id taken out."""
    return TRACK.sub("anon_…", ABS_PATH.sub("<path>", text))


def redact(obj: Any) -> Any:
    """Track ids out, long strings cut, private keys dropped (the reviewer gets counts and codes, not words)."""
    if isinstance(obj, dict):
        return {k: redact(v) for k, v in obj.items() if str(k).lower() not in PRIVATE_KEYS}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        s = TRACK.sub("anon_…", obj)
        return s if len(s) <= MAX_STR else s[:MAX_STR] + "…"
    return obj


def private_file(path: Path) -> bool:
    """A run's private files by name (prompts, transcripts, memory, journals, horizon/ ...): the file's own name,
    or a folder named exactly ``horizon`` or ``sidecar``. An evidence folder named after an item is not private."""
    folders = set(path.parts[:-1])
    return (path.name.startswith(PRIVATE_NAMES) or bool(folders & {"horizon", "sidecar"})
            or path.suffix.lower() in (".gguf", ".wav"))


def packable(rel: Path) -> bool:
    """The package's allowlist: the three top-level files and typed JSON under evidence/<item>/."""
    if rel.as_posix() in PACKED:
        return True
    return len(rel.parts) == 3 and rel.parts[0] == "evidence" and rel.suffix == ".json"


def privacy_problems(root: Path) -> list[str]:
    """Anything among the files that would be packed that should not leave: a private file name, a track id or an
    absolute path in any text, or (sprint 2a fix) a JSON string under evidence/ that is not a typed token."""
    out = []
    for f in sorted(root.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(root)
        if not packable(rel):
            continue
        if private_file(rel):
            out.append(f"{rel}: a private file")
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if TRACK.search(text):
            out.append(f"{rel}: holds a track id")
        if ABS_PATH.search(text):
            out.append(f"{rel}: holds a local path")
        if rel.parts[0] == "evidence":
            try:
                if typed(json.loads(text)) != json.loads(text):
                    out.append(f"{rel}: holds free text")
            except ValueError:
                out.append(f"{rel}: not JSON")
    return out


# ---------- running ----------

def _fill(s: str, values: dict[str, str]) -> str:
    base = {"python": sys.executable, "repo": str(REPO)}
    base.update(values)
    for k, v in base.items():
        s = s.replace("{" + k + "}", v)
    return s


def run_item(it: dict[str, Any], values: dict[str, str], evidence: Path, local: Path | None = None) -> dict[str, Any]:
    cmd = [_fill(str(x), values) for x in it["command"]]
    run_dir = Path(values["run_dir"]) if it.get("run") else None
    started = _dt.datetime.now()
    # S2c: ``then`` runs further commands after the main one, with the same placeholders (a check of the same run
    # folder, say); the item's exit is the first non-zero one, and a failed step stops the rest.
    code, out = 0, ""
    for step in [cmd] + [[_fill(str(x), values) for x in c] for c in (it.get("then") or [])]:
        step_code, step_out = run_bounded(step, int(it.get("timeout_s", 1800)))
        out += step_out
        if step_code != 0:
            code = step_code
            break
    seconds = round((_dt.datetime.now() - started).total_seconds(), 1)
    evidence.mkdir(parents=True, exist_ok=True)
    # The Sprint 2a Windows review: the log, collected text files and anything not typed stay local (next to the
    # package, never in it); the evidence holds typed facts only.
    local = local if local is not None else evidence / "_local"
    local.mkdir(parents=True, exist_ok=True)
    lines = out.strip().splitlines()
    (local / f"{evidence.name}.log").write_text("\n".join(lines[-LOG_LINES:]) + "\n", encoding="utf-8")
    (evidence / "log_tail.txt").write_text(f"the log stays local ({len(lines)} lines); it is never packed\n", encoding="utf-8")
    summary = None
    if run_dir is not None and (run_dir / "summary.json").is_file():
        summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
        # The run's summary stays local; only the fields the checklist names (report, checks) are exported.
        (local / f"{evidence.name}.facts.json").write_text(json.dumps(typed(summary), indent=1, sort_keys=True),
                                                           encoding="utf-8")
    for pattern in it.get("collect") or []:
        for f in sorted(REPO.glob(_fill(pattern, values))):
            if not f.is_file() or private_file(f.relative_to(REPO)):
                continue
            if f.suffix == ".json":
                (evidence / f.name).write_text(json.dumps(typed(json.loads(f.read_text(encoding="utf-8"))), indent=1,
                                                          sort_keys=True), encoding="utf-8")
            else:
                shutil.copyfile(f, local / f"{evidence.name}__{f.name}")       # text and tables: local only
    checks = []
    for c in it.get("accept") or []:
        ok, value, what = evaluate(c, code, summary, run_dir)
        checks.append({"criterion": scrub(what), "value": typed(value), "holds": ok})
    inconclusive = []
    for c in it.get("inconclusive_if") or []:
        ok, value, what = evaluate(c, code, summary, run_dir)
        if ok:
            inconclusive.append({"criterion": scrub(what), "value": typed(value)})
    if run_dir is not None and summary is None:
        status, reason = FAIL, "the run wrote no summary.json"
    elif inconclusive:
        status, reason = INCONCLUSIVE, "; ".join(f"{x['criterion']} ({x['value']})" for x in inconclusive)
    elif all(c["holds"] for c in checks):
        status, reason = PASS, ""
    else:
        bad = [c for c in checks if not c["holds"]]
        status, reason = FAIL, "; ".join(f"{c['criterion']}: got {c['value']}" for c in bad[:3])
    report = {}
    source = summary or {}
    if it.get("report_from"):
        f = REPO / _fill(str(it["report_from"]), values)
        source = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    for path in it.get("report") or []:
        found, value = lookup(source, path)
        report[path] = typed(value) if found else None
    return {"status": status, "reason": scrub(reason), "exit": code, "seconds": seconds, "checks": checks, "report": report,
            "run_dir": str(run_dir.relative_to(REPO)) if run_dir is not None and run_dir.is_relative_to(REPO) else None}


def run_checklist(data: dict[str, Any], only: list[str] | None, allow_load: bool, out_root: Path,
                  stamp: str | None = None) -> tuple[Path, dict[str, Any]]:
    env = environment()
    stamp = stamp or _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    sha7 = (env["sha"] or "nosha")[:7]
    review_dir = out_root / f"{data['checklist_id']}_{sha7}_{stamp}"
    (review_dir / "evidence").mkdir(parents=True, exist_ok=True)
    cache: dict[str, Any] = {}
    pre = data.get("preconditions") or {}
    results = []
    for it in data["items"]:
        row: dict[str, Any] = {"id": it["id"], "kind": it["kind"], "title": it["title"]}
        if it["kind"] == "OWNER":
            row.update(status=NOT_RUN, reason="for the owner", look_for=it.get("look_for", ""))
            results.append(row)
            continue
        if only and it["id"] not in only:
            row.update(status=NOT_RUN, reason="left out by --only")
            results.append(row)
            continue
        if it.get("opt_in") and not (only and it["id"] in only):
            # S2c3 (the review): an experiment that needs the owner's approval never runs by default; it runs only
            # when named with --only.
            row.update(status=NOT_RUN, reason="opt-in: name it with --only to run it")
            results.append(row)
            continue
        blocked = []
        load = None
        for name in it.get("requires") or []:
            r = check_precondition(name, pre[name], allow_load, cache)
            if not r["ok"]:
                blocked.append(f"{name}: {r['why']}")
            if r.get("load"):
                load = r.get("baseline_mib")
        if blocked:
            row.update(status=BLOCKED, reason="; ".join(blocked))
            results.append(row)
            print(f"  BLOCKED  {it['id']}: {row['reason']}")
            continue
        values = {"run_dir": str((REPO / "runs" / f"review_{data['checklist_id']}_{it['id']}_{stamp}").resolve()),
                  "stamp": stamp, "review_dir": str(review_dir)}
        print(f"  ...      {it['id']}: {it['title']}", flush=True)
        row.update(run_item(it, values, review_dir / "evidence" / it["id"], review_dir / "local"))
        if it.get("timing"):
            row["meaning"] = "PASS means the batch ran; its D-87 verdict is reported separately"
        if it.get("timing"):
            # S2c (the Sprint 2c Windows review): every timing row carries its load, whether or not the item required
            # the GPU precondition (the focused frames item ran at 3,192 MiB unlabelled); unknown load is provisional.
            used = load if load is not None else gpu_baseline_mib()[0]
            under = None if used is None else used > BASELINE_LIMIT_MIB
            row["load"] = {"baseline_mib": used, "limit_mib": BASELINE_LIMIT_MIB, "under_load": under}
            if under is not False:
                row["provisional"] = True
                row["provisional_reason"] = ("GPU baseline unknown" if used is None
                                             else f"run under GPU load (baseline {used} MiB)")
        results.append(row)
        print(f"  {row['status']:<8} {it['id']}{' (PROVISIONAL)' if row.get('provisional') else ''}"
              f"{': ' + row['reason'] if row['reason'] else ''}")
    counts = {s: sum(1 for r in results if r["status"] == s) for s in (PASS, FAIL, INCONCLUSIVE, BLOCKED, NOT_RUN)}
    doc = {"checklist_id": data["checklist_id"], "title": data["title"], "reviewed_sha": data.get("reviewed_sha"),
           "head_sha": env["sha"], "stamp": stamp, "allow_load": allow_load, "counts": counts,
           "preconditions": {k: {kk: vv for kk, vv in v.items() if kk != "load"} for k, v in cache.items()},
           "items": results}
    # The runner's own words can still carry a path (an exception, a precondition's command): scrubbed on the way out.
    (review_dir / "results.json").write_text(scrub(json.dumps(doc, indent=1, sort_keys=True)), encoding="utf-8")
    (review_dir / "environment.json").write_text(scrub(json.dumps(env, indent=1, sort_keys=True)), encoding="utf-8")
    (review_dir / "REVIEW.md").write_text(scrub(review_md(doc, env)), encoding="utf-8")
    if pack_audited(review_dir) is None:
        print(f"  the package was NOT made: see {review_dir / 'PRIVACY_REFUSED.txt'}")
    return review_dir, doc


def pack_audited(review_dir: Path) -> Path | None:
    """Audit what would be packed; refuse (no zip, PRIVACY_REFUSED.txt) on any problem."""
    problems = privacy_problems(review_dir)
    if problems:
        (review_dir / "PRIVACY_REFUSED.txt").write_text("\n".join(problems) + "\n", encoding="utf-8")
        return None
    return pack(review_dir)


def review_md(doc: dict[str, Any], env: dict[str, Any]) -> str:
    lines = [f"# {doc['title']}", "",
             f"Checklist `{doc['checklist_id']}` · reviewed SHA `{doc.get('reviewed_sha')}` · HEAD `{(env['sha'] or '?')[:12]}`"
             f"{' (modified)' if env['dirty'] else ''} · {doc['stamp']}", "",
             f"{env['os']} · Python {env['python']} · {env['godot'] or 'no Godot'} · GPU {env['gpu'] or 'none'}"
             f" ({env['gpu_used_mib']} of {env['gpu_total_mib']} MiB in use at start)", "",
             "| Item | Status | Reason | Seconds |", "|---|---|---|---|"]
    for r in doc["items"]:
        st = r["status"] + (" (PROVISIONAL)" if r.get("provisional") else "")
        lines.append(f"| {r['id']}: {r['title']} | {st} | {str(r.get('reason', '')).replace('|', '/')} | {r.get('seconds', '')} |")
    owner = [r for r in doc["items"] if r["kind"] == "OWNER"]
    if owner:
        lines += ["", "## For the owner", ""] + [f"- **{r['id']}**: {r['title']}. {r.get('look_for', '')}" for r in owner]
    reported = [r for r in doc["items"] if r.get("report")]
    if reported:
        lines += ["", "## Reported values", ""]
        for r in reported:
            lines.append(f"- **{r['id']}**: " + "; ".join(f"`{k}` = {json.dumps(v)}" for k, v in r["report"].items()))
    lines += ["", f"Counts: {json.dumps(doc['counts'])}", ""]
    return "\n".join(lines)


def pack(review_dir: Path) -> Path:
    zpath = review_dir / "review_package.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(review_dir.rglob("*")):
            if f.is_file() and f != zpath and packable(f.relative_to(review_dir)):
                z.write(f, f.relative_to(review_dir))
    return zpath


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("checklist", type=Path)
    ap.add_argument("--only", action="append", default=None, help="run only this item id (repeatable)")
    ap.add_argument("--allow-load", action="store_true", help="run timing items under GPU load (marked PROVISIONAL)")
    ap.add_argument("--out", type=Path, default=REPO / "review")
    ap.add_argument("--list", action="store_true", help="list the items and exit")
    ap.add_argument("--dry-run", action="store_true", help="check the preconditions and show what would run")
    args = ap.parse_args(argv)
    try:
        data = load_checklist(args.checklist)
    except (ChecklistError, OSError, yaml.YAMLError) as exc:
        print(f"bad checklist: {exc}")
        return 2
    if args.list or args.dry_run:
        cache: dict[str, Any] = {}
        for it in data["items"]:
            pre = [f"{n}: {'ok' if (r := check_precondition(n, data['preconditions'][n], args.allow_load, cache))['ok'] else 'BLOCKED ' + r['why']}"
                   for n in it.get("requires") or []] if args.dry_run else []
            print(f"  {it['kind']:<5} {it['id']}: {it['title']}" + (f"  [{'; '.join(pre)}]" if pre else ""))
        return 0
    review_dir, doc = run_checklist(data, args.only, args.allow_load, args.out)
    print(f"\n{json.dumps(doc['counts'])}\nwrote {review_dir}")
    bad = [r for r in doc["items"] if r["kind"] == "AUTO" and r["status"] in (FAIL, BLOCKED)]
    return 1 if bad else 0


if __name__ == "__main__":
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    sys.exit(main())
