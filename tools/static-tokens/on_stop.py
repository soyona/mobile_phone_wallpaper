"""Project-local Codex Stop hook. Process only the supplied project session."""
import json
import re
import sys
import time
from argparse import Namespace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import token_meter as meter

SET = re.compile(r"sets/static/\d{4}-\d\d-\d\d_[^/\r\n]{1,140}?_(S\d{4}[a-z])\b")
ID = re.compile(r"\bS[0-9]{4}[a-z]\b")


def identify(path):
    """Return turn numbers from static tool activity, never from chat examples."""
    signals = []
    with path.open("rb") as src:
        for line in src:
            if not line.endswith(b"\n"):
                break
            if not any(x in line for x in (b'"task_started"', b'"custom_tool_call"', b'"function_call"')):
                continue
            obj = json.loads(line)
            item = obj.get("payload") or {}
            if obj["type"] == "event_msg" and item.get("type") == "task_started":
                signals.append([set(), False, False, False])
            if not signals or obj["type"] != "response_item" or item.get("type") not in ("function_call","custom_tool_call"):
                continue
            cmd = (item.get("input") or item.get("arguments") or "").replace(chr(92), "/")
            cmd = re.sub("/+", "/", cmd)
            if "tools/static-tokens" in cmd or "register_publish.py" in cmd or "record_publication.py" in cmd:
                continue
            ids = SET.findall(cmd)
            init = "script/static/initialize.ps1" in cmd and "-Manifest" in cmd
            if init or "script/static/finalize.py" in cmd:
                ids.extend(ID.findall(cmd))
            signals[-1][0].update(ids)
            if ids or "script/static/runtime.ps1" in cmd or init or "script/static/finalize.py" in cmd:
                signals[-1][1] = True
            if "script/static/finalize.py" in cmd:
                signals[-1][2] = True
            if "script/live/" in cmd or "preprocessing/" in cmd or "sets/live/" in cmd:
                signals[-1][3] = True
    group = None
    pending = []
    found = {}
    for i, (ids, activity, finish, mixed) in enumerate(signals, 1):
        if len(ids) > 1 or mixed:
            group, pending = None, []
            continue
        if not activity:
            continue
        if ids:
            group = next(iter(ids))
        if group:
            found.setdefault(group, []).extend(pending+[i])
            pending = []
        else:
            pending.append(i)
        if finish:
            group, pending = None, []
    return found


def run(data):
    if data.get("hook_event_name") != "Stop" or Path(data["cwd"]).resolve() != ROOT:
        return
    thread = data["session_id"]
    path = Path(data["transcript_path"]).resolve()
    if not path.is_relative_to(meter.HOME.resolve()):
        return
    day = "-".join(path.parts[-4:-1])
    if meter.locate(thread, day).resolve() != path:
        return
    groups = identify(path)
    if not groups:
        return
    turns, source = meter.read_log(thread, day)
    if isinstance(source, dict) and "subagent" in source:
        return
    batches = {}
    for group, numbers in groups.items():
        args = Namespace(thread=thread, date=day, role="main", stage=None, rework=None,
                         turns=",".join(map(str,numbers)))
        batches[group] = meter.collect(args, turns, source)
    meter.publish(batches)


if __name__ == "__main__":
    try:
        data = json.load(sys.stdin.buffer)
        time.sleep(2)  # allow the final usage and task_complete events to flush
        run(data)
    except Exception as exc:
        meter.OUT.mkdir(parents=True, exist_ok=True)
        meter.save(meter.OUT/"last-error.txt", time.strftime("%Y-%m-%d %H:%M:%S ") + type(exc).__name__)
    print("{}")
