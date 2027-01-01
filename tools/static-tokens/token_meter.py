"""Offline static wallpaper usage analysis from explicitly selected Codex turns."""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "metrics/static"
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
STAGES = "01 02 03A 03B 04 05 06 未分类".split()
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
                active = turns[pos] = dict(events=[], closed=False, time=obj.get("timestamp", ""))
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


def collect(args, turns, source):
    selected = {i for i,t in enumerate(turns.values(),1) if t["closed"]} if not args.turns else set()
    for item in args.turns.split(",") if args.turns else ():
        if not re.fullmatch(r"[1-9][0-9]*(?:-[1-9][0-9]*)?", item):
            raise ValueError("轮次示例 1,3-5")
        first, last = int(item.split("-")[0]), int(item.split("-")[-1])
        if not first <= last <= len(turns):
            raise ValueError("轮次范围无效")
        selected.update(range(first, last+1))
    if not selected:
        raise ValueError("尚无已结束轮次")
    parent = None
    if isinstance(source, dict) and "subagent" in source:
        parent = source["subagent"]["thread_spawn"]["parent_thread_id"]
    if bool(parent) != (args.role != "main"):
        raise ValueError("角色与线程类型不符")
    rows = []
    for i, (key, turn) in enumerate(turns.items(), 1):
        if i not in selected:
            continue
        usage = None
        diffs = [d for _, d in turn["events"]]
        if diffs and all(d is not None for d in diffs):
            sums = [sum(col) for col in zip(*diffs)]
            usage = dict(zip(FIELDS, sums), uncached_input_tokens=sums[0]-sums[1])
        rows.append(dict(thread=args.thread, date=args.date, turn=key, number=i, time=turn["time"],
                         parent=parent, role=args.role, stage=args.stage, rework=args.rework,
                         events=len(diffs), closed=turn["closed"], usage=usage))
    return rows


def merge(db, group, incoming):
    rows = db.setdefault(group, [])
    for row in incoming:
        if row["parent"] and not any(r["thread"] == row["parent"] and r["role"] == "main" for r in rows):
            raise ValueError("请先导入本组对应的主线程")
        for other, records in db.items():
            for old in records:
                if old["thread"] != row["thread"] or old["turn"] != row["turn"]:
                    continue
                if other != group:
                    raise ValueError("该轮已归属其他作品组")
                if old["closed"] and old["usage"] and old["usage"] != row["usage"]:
                    raise ValueError("已结算用量变化，请核对日志")
                if old["usage"] and (not row["usage"] or old["usage"]["total_tokens"] > row["usage"]["total_tokens"]):
                    raise ValueError("日志不完整，保留原记录")
                if row["stage"] is None:
                    row["stage"] = old["stage"]
                if row["rework"] is None:
                    row["rework"] = old["rework"]
                rows.remove(old)
                break
        row["stage"] = row["stage"] or "未分类"
        row["rework"] = bool(row["rework"])
        rows.append(row)
    return rows


def report(group, rows):
    lines = [f"# {group} 静态壁纸 Token", "",
             "仅统计导入轮次，角色分列。阶段与返工由分析时指定，返工已含在阶段内。待结算轮次需重新导入。", "",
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
    lines += ["", "## 各轮消耗（按未缓存输入降序）", "",
              "|开始时间 UTC|轮次|角色|阶段|计量事件数|未缓存输入|缓存命中率|输出|总量|",
              "|---|---:|---|---|---:|---:|---:|---:|---:|"]
    for row in sorted(rows, key=lambda r: (r["usage"] or {}).get("uncached_input_tokens",-1), reverse=True):
        u = row["usage"]
        rate = f'{u["cached_input_tokens"]/u["input_tokens"]:.1%}' if u and u["input_tokens"] else "—"
        nums = f'{u["uncached_input_tokens"]:,}|{rate}|{u["output_tokens"]:,}|{u["total_tokens"]:,}' if u else "—|—|—|—"
        lines.append(f'|{row["time"]}|{row["number"]}|{row["role"]}|{row["stage"]}|{row["events"]}|{nums}|')
    return "\n".join(lines) + "\n"


def save(path, data):
    with tempfile.NamedTemporaryFile("w", encoding="utf8", dir=OUT, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", nargs="?")
    parser.add_argument("--thread", default=os.environ.get("CODEX_THREAD_ID", ""))
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--turns", help="轮次，例如 1,3-5")
    parser.add_argument("--role", choices=["main", "worker", "review"], default="main")
    parser.add_argument("--stage", choices=STAGES)
    parser.add_argument("--rework", action=argparse.BooleanOptionalAction, default=None)
    args = parser.parse_args()
    if args.group and not re.fullmatch(r"S[0-9]{4}[a-z]", args.group):
        parser.error("需要静态作品编号")
    if args.turns and not args.group:
        parser.error("指定轮次时需提供作品编号")
    turns, source = read_log(args.thread, args.date)
    if not args.group:
        for i, turn in enumerate(turns.values(), 1):
            print(i, turn["time"], len(turn["events"]), "已结束" if turn["closed"] else "未结束")
        return
    incoming = collect(args, turns, source)
    publish({args.group: incoming})
    print(OUT/"reports"/(args.group+".md"))


def summary(db):
    lines = ["# 静态壁纸 Token 统计", "",
             "按主会话未缓存输入降序排列。点击编号查看各轮明细。子线程单列，未导入显示 —。仅统计已识别的轮次。", "",
             "|作品|主会话轮次|总 Token|未缓存输入|缓存命中率|输出|执行|独评|状态|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    def amount(rows, key, role="main"):
        return sum(r["usage"][key] for r in rows if r["role"] == role and r["usage"])
    groups = sorted(db.items(), key=lambda pair: amount(pair[1],"uncached_input_tokens"), reverse=True)
    if not groups:
        return "\n".join(lines[:3]+["","暂无已识别的静态创作数据。"])+"\n"
    for group, rows in groups + [("累计", [r for part in db.values() for r in part])]:
        title = f"[{group}](reports/{group}.md)" if group in db else group
        count = sum(r["role"]=="main" for r in rows)
        inp = amount(rows,"input_tokens")
        rate = f'{amount(rows,"cached_input_tokens")/inp:.1%}' if inp else "—"
        def metric(role="main", key="total_tokens"):
            if not any(r["role"]==role and r["usage"] for r in rows):
                return "—"
            return f"{amount(rows,key,role):,}"
        state = "缺失" if any(not r["usage"] for r in rows) else ("待结算" if any(not r["closed"] for r in rows) else "已结算")
        lines.append(f'|{title}|{count}|{metric()}|{metric(key="uncached_input_tokens")}|{rate}|{metric(key="output_tokens")}|{metric("worker")}|{metric("review")}|{state}|')
    return "\n".join(lines)+"\n"


def publish(batches):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "meter.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        path = OUT / "usage.json"
        db = json.loads(path.read_text("utf8")) if path.exists() else {}
        for group, incoming in batches.items():
            merge(db, group, incoming)
        (OUT/"reports").mkdir(exist_ok=True)
        save(path, json.dumps(db, indent=2))
        for group in batches:
            save(OUT/"reports"/(group+".md"), report(group, db[group]))
        save(OUT/"Token统计.md", summary(db))



if __name__ == "__main__":
    try:
        if sys.stdout.encoding.lower() != "utf-8" and not sys.stdout.isatty():
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"分析失败。{error}")
