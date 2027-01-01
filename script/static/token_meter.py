"""Static wallpaper metering. Only the main agent writes checkpoints."""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / ".runtime/static-tokens"
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
STAGES = "01 02 03A 03B 04 05 06".split()
FIELDS = "input_tokens cached_input_tokens output_tokens reasoning_output_tokens total_tokens".split()


def locate(thread, day):
    if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", thread):
        raise ValueError("需要准确的线程 UUID")
    folder = HOME / date.fromisoformat(day).strftime("%Y/%m/%d")
    files = list(folder.glob(f"rollout-*-{thread}.jsonl"))
    if len(files) != 1:
        raise ValueError(f"{day} 无法唯一定位线程，请指定启动日 --date")
    return files[0]


def read_log(thread, day):
    turns = {}
    prev = None
    active = None
    meta = None
    with locate(thread, day).open("rb") as src:
        for pos, raw in enumerate(src, 1):
            if not raw.endswith(b"\n"):
                raise ValueError("日志仍在写入，请重试")
            if not any(k in raw for k in (b'"session_meta"', b'"event_msg"')):
                continue
            obj = json.loads(raw)
            p = obj.get("payload") or {}
            if obj["type"] == "session_meta":
                meta = p
                continue
            if obj["type"] != "event_msg":
                continue
            kind = p.get("type")
            if kind == "task_started":
                active = turns[pos] = dict(events=[], closed=False)
            elif kind == "task_complete" and active is not None:
                active["closed"] = True
                active = None
            elif kind == "token_count" and p.get("info"):
                info = p["info"]
                now = [info["total_token_usage"][k] for k in FIELDS]
                if prev is None and info.get("last_token_usage") == info["total_token_usage"]:
                    prev = [0] * len(now)
                if active is not None and now != prev:
                    diff = None if prev is None else [a-b for a,b in zip(now, prev)]
                    if diff and (min(diff) < 0 or diff[1] > diff[0] or diff[4] != diff[0]+diff[2]):
                        diff = None
                    active["events"].append((pos, diff))
                prev = now
    if not meta or meta["id"] != thread or not turns:
        raise ValueError("线程身份或轮次缺失")
    return turns, meta.get("source")


def update(rows, turns):
    for row in rows:
        if row.get("closed"):
            continue
        turn = turns[row["turn"]]
        end = row.get("stop")
        events = [(n,d) for n,d in turn["events"] if row["start"] < n and (end is None or n <= end)]
        if row.get("through", 0) > (events[-1][0] if events else row["start"]):
            raise ValueError("日志截断，保留原记录")
        row["closed"] = end is not None or turn["closed"]
        row["through"] = events[-1][0] if events else row["start"]
        row["usage"] = None
        if events and all(d is not None for _,d in events):
            sums = [sum(col) for col in zip(*(d for _,d in events))]
            row["usage"] = dict(zip(FIELDS, sums), uncached_input_tokens=sums[0]-sums[1])


def mark(rows, turns, thread, day, stage, role, rework):
    label = dict(stage=stage, role=role, rework=rework)
    for key in ([max(turns)] if role == "main" else turns):
        same = [r for r in rows if r["thread"] == thread and r["turn"] == key]
        start = key
        if same:
            last = same[-1]
            if role != "main" and last["role"] == role:
                continue  # prior child turns retain their original attribution
            if all(last[k] == v for k,v in label.items()):
                continue
            if role != "main" or last["closed"] or not last.get("usage"):
                raise ValueError("重复归属或尚无新计量事件")
            start = last["stop"] = last["through"]
            last["closed"] = True
        rows.append(dict(label, thread=thread, date=day, turn=key, start=start))
    update([r for r in rows if r["thread"] == thread], turns)


def report(group, rows):
    lines = [f"# {group} 静态壁纸 Token", "",
             "按已采集轮次统计。阶段为估算，角色分列。返工已含在对应阶段内。待结算值会随刷新变化。", "",
             "|阶段|角色|输入|缓存|未缓存|输出|推理|总量|其中返工|状态|",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for stage in STAGES + ["合计"]:
        for role, name in zip(("main","worker","review"), ("主","执行","独评")):
            part = [r for r in rows if r["role"] == role and stage in (r["stage"], "合计")]
            if not part:
                continue
            status = []
            if any(not r.get("usage") or r.get("error") for r in part):
                status.append("缺失")
            if any(not r.get("closed") for r in part):
                status.append("待结算")
            valid = [r for r in part if r.get("usage")]
            fields = FIELDS[:2] + ["uncached_input_tokens"] + FIELDS[2:]
            values = [sum(r["usage"][k] for r in valid) for k in fields]
            values.append(sum(r["usage"]["total_tokens"] for r in valid if r["rework"]))
            nums = "|".join(f"{v:,}" if valid else "—" for v in values)
            lines.append(f"|{stage}|{name}|{nums}|{'、'.join(status) or '已结算'}|")
    return "\n".join(lines) + "\n"


def save(path, data):
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=OUT, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group")
    parser.add_argument("stage", nargs="?", choices=STAGES)
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--rework", action="store_true")
    parser.add_argument("--child", nargs=2, metavar=("ROLE","UUID"))
    parser.add_argument("--missing", choices=["main", "worker", "review"])
    parser.add_argument("--bind", help="draft thread UUID")
    args = parser.parse_args()
    parent = os.environ.get("CODEX_THREAD_ID", "")
    group = "draft-" + parent if args.group == "draft" else args.group
    if not re.fullmatch(r"S[0-9]{4}[a-z]|draft-[a-f0-9-]{36}", group):
        parser.error("需要静态编号或 draft")
    path = OUT / "usage.json"
    db = json.loads(path.read_text("utf8")) if path.exists() else {}
    if args.bind:
        if not re.fullmatch(r"[a-f0-9-]{36}", args.bind) or group.startswith("draft-"):
            parser.error("需要草稿线程 UUID 和正式编号")
        if group in db:
            parser.error("目标编号已有记录")
        db[group] = db.pop("draft-" + args.bind)
    if not args.stage and group not in db:
        parser.error("尚无记录")
    rows = db.setdefault(group, [])
    role, thread = args.child or ("main", parent)
    if args.missing:
        if not args.stage or args.child:
            parser.error("缺口需指定阶段，不同时使用 --child")
        gap = dict(stage=args.stage, role=args.missing, thread=None, closed=True,
                   usage=None, rework=args.rework, error=True)
        if gap not in rows:
            rows.append(gap)
        args.stage = None
    if role not in ("worker","review","main") or (args.child and (role == "main" or not args.stage)):
        parser.error("--child 需指定阶段和 worker 或 review")
    days = {r["thread"]:r["date"] for r in rows if not r.get("closed") and r.get("thread")}
    if args.stage:
        days[thread] = next((r["date"] for r in rows if r["thread"] == thread), args.date)
    failed = False
    for tid, day in days.items():
        subset = [r for r in rows if r["thread"] == tid]
        try:
            turns, source = read_log(tid, day)
            if args.stage and tid == thread:
                if args.child:
                    if not isinstance(source, dict) or source.get("subagent",{}).get("thread_spawn",{}).get("parent_thread_id") != parent:
                        raise ValueError("无法验证子线程归属")
                for other, records in db.items():
                    if other != group and any(r["thread"] == tid and (args.child or r["turn"] == max(turns)) for r in records):
                        raise ValueError("该轮已登记在其他作品组")
            update(subset, turns)
            for r in subset:
                r.pop("error", None)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
            print(f"计量缺失 {tid}: {err}", file=sys.stderr)
            failed = True
            for r in subset:
                if not r.get("closed"):
                    r["error"] = True
            if args.stage and tid == thread:
                raise
            continue
        if args.stage and tid == thread:
            mark(rows, turns, tid, day, args.stage, role, args.rework)
    OUT.mkdir(parents=True, exist_ok=True)
    save(path, json.dumps(db, indent=2))
    save(OUT / (group + ".md"), report(group, rows))
    if args.bind:
        (OUT / ("draft-" + args.bind + ".md")).unlink(missing_ok=True)
    print(group, "有缺失" if any(not r.get("usage") or r.get("error") for r in rows) else "已采集",
          "待结算" if any(not r["closed"] for r in rows) else "已结算")
    return int(failed)


if __name__ == "__main__":
    try:
        if sys.stdout.encoding.lower() != "utf-8" and not sys.stdout.isatty():
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT / "meter.lock").open("a+b") as lock:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"计量失败，请记录缺口并继续制作。{error}")
