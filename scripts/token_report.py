"""Token usage report for a task.

Usage:
  python -I <memkit>/scripts/token_report.py [--since <start UTC> | --task N] [--until <end UTC>] [--details] [--session <id>]
  python -I <memkit>/scripts/token_report.py --list      # recent prompts of the session, numbered for --task

Without --since, the task start comes from .claude/memkit/.prompts.log (written by the prompt-mark hook on every
prompt): --task 1 (default) starts at the user's last prompt, --task 3 at the third from the end.

Prints one number: tokens for the task (fresh input + cached input + output, main conversation and subagents).
If the total exceeds token_threshold from .claude/memkit.json, a second line reminds about the optimization report.
--details adds a breakdown. Duplicates (one reply split over several lines) are dropped by message.id.
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def collect(path, since, seen, until=None):
    tot = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "calls": 0}
    models = {}
    try:
        fh = open(path, encoding="utf-8")
    except OSError:
        return tot, models
    with fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("type") != "assistant":
                continue
            ts = rec.get("timestamp", "")
            if since and ts < since:
                continue
            if until and ts >= until:
                continue
            msg = rec.get("message") or {}
            mid = msg.get("id") or rec.get("uuid")
            if mid in seen:
                continue
            seen.add(mid)
            u = msg.get("usage") or {}
            tot["input"] += u.get("input_tokens", 0) or 0
            tot["cache_write"] += u.get("cache_creation_input_tokens", 0) or 0
            tot["cache_read"] += u.get("cache_read_input_tokens", 0) or 0
            tot["output"] += u.get("output_tokens", 0) or 0
            tot["calls"] += 1
            m = msg.get("model", "?")
            models[m] = models.get(m, 0) + 1
    return tot, models


def add(a, b):
    for k in a:
        a[k] += b[k]


def total(t):
    return t["input"] + t["cache_write"] + t["cache_read"] + t["output"]


def main():
    common.utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="ISO UTC, e.g. 2026-11-24T15:09:14Z")
    ap.add_argument("--task", type=int, default=1, help="start = the Nth prompt from the end of the session (default 1)")
    ap.add_argument("--list", action="store_true", help="list recent prompts of the session with numbers")
    ap.add_argument("--session", help="session id; defaults to the newest transcript")
    ap.add_argument("--until", help="ISO UTC end of the task (default: now)")
    ap.add_argument("--details", action="store_true", help="add a breakdown (cache, output, subagents)")
    a = ap.parse_args()
    root = common.project_root()
    cfg = common.load_config(root)
    proj = common.transcripts_dir(root)
    if a.session:
        main_path = os.path.join(proj, a.session + ".jsonl")
    else:
        files = sorted(glob.glob(os.path.join(proj, "*.jsonl")), key=os.path.getmtime)
        if not files:
            sys.exit(f"no transcripts found in {proj}")
        main_path = files[-1]
    sid = os.path.splitext(os.path.basename(main_path))[0]
    if a.list or not a.since:
        prompts = []
        log = os.path.join(root, common.STATE_REL, ".prompts.log")
        if os.path.exists(log):
            with open(log, encoding="utf-8") as fh:
                for ln in fh:
                    parts = ln.rstrip("\n").split("\t")
                    if len(parts) >= 2 and parts[1] == sid:
                        prompts.append(parts)
        if a.list:
            for i, pr in enumerate(reversed(prompts[-15:]), 1):
                print(f"{i}: {pr[0]}  {pr[2] if len(pr) > 2 else ''}")
            return
        if len(prompts) < a.task:
            sys.exit("no prompt time recorded in .claude/memkit/.prompts.log; pass --since manually")
        a.since = prompts[-a.task][0]
    seen = set()
    main_tot, main_models = collect(main_path, a.since, seen, a.until)
    sub_tot = {k: 0 for k in main_tot}
    sub_models = {}
    for p in glob.glob(os.path.join(proj, sid, "subagents", "*.jsonl")):
        t, m = collect(p, a.since, seen, a.until)
        add(sub_tot, t)
        for k, v in m.items():
            sub_models[k] = sub_models.get(k, 0) + v
    all_t = dict(main_tot)
    add(all_t, sub_tot)
    n = total(all_t)
    print(f"**Tokens for this task: {common.fmt(n)}**")
    threshold = int(cfg.get("token_threshold") or common.MIN_THRESHOLD)
    if n > threshold:
        print(f"Above the {common.fmt(threshold)} threshold: add an \"Optimization report\" (six lists), "
              "record it in the log marked \"(not implemented)\" and suggest a new chat.")
    if a.details:
        for k, v in sub_models.items():
            main_models[k] = main_models.get(k, 0) + v
        print(f"- of which subagents: {common.fmt(total(sub_tot))}" if sub_tot["calls"] else "- no subagents")
        print(f"- fresh input {common.fmt(all_t['input'] + all_t['cache_write'])}, cached input {common.fmt(all_t['cache_read'])}, "
              f"output {common.fmt(all_t['output'])}")
        print(f"- model calls {all_t['calls']}: " + ", ".join(f"{k} ×{v}" for k, v in main_models.items()))


if __name__ == "__main__":
    main()
