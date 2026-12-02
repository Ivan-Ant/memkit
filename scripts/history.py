"""History search: "how did we do X last time?".

Usage:
  python -I <memkit>/scripts/history.py <words...> [--days N] [--limit N] [--log-only]

Step 1: log entries (files.log from .claude/memkit.json) containing all words: heading + matching lines.
Step 2: this project's Claude Code session transcripts (~/.claude/projects/<project>/*.jsonl, no subagents):
        date, session, speaker and a snippet around the match. Message text only, no tool calls.
Case-insensitive; all words must match.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

CTX = 160
SKIP = ("<", "Base directory for this skill", "This session is being continued")


def match_all(text, words):
    low = text.lower()
    return all(w in low for w in words)


def snippet(text, words):
    low = text.lower()
    i = low.find(words[0])
    a, b = max(0, i - CTX), min(len(text), i + len(words[0]) + CTX)
    s = text[a:b].replace("\n", " ").strip()
    return ("…" if a else "") + s + ("…" if b < len(text) else "")


def search_log(path, name, words, limit):
    try:
        with open(path, encoding="utf-8") as fh:
            txt = fh.read()
    except OSError:
        print(f"## {name}: file not found")
        return 0
    entries = re.split(r"\n(?=## \[)", txt)
    hits = [e for e in entries if e.startswith("## [") and match_all(e, words)]
    print(f"## {name}: {len(hits)} entries")
    for e in hits[-limit:]:
        lines = e.splitlines()
        print(lines[0])
        for ln in lines[1:]:
            if any(w in ln.lower() for w in words):
                print("   " + (ln[:300] + "…" if len(ln) > 300 else ln))
    return len(hits)


def texts(rec):
    m = rec.get("message") or {}
    c = m.get("content")
    if isinstance(c, str):
        yield c
    elif isinstance(c, list):
        for x in c:
            if isinstance(x, dict) and x.get("type") == "text":
                yield x.get("text", "")


def search_transcripts(proj, words, days, limit):
    files = sorted(glob.glob(os.path.join(proj, "*.jsonl")), key=os.path.getmtime, reverse=True)
    if days:
        edge = dt.datetime.now().timestamp() - days * 86400
        files = [f for f in files if os.path.getmtime(f) >= edge]
    print(f"\n## Sessions ({len(files)} transcripts)")
    shown = 0
    for f in files:
        sid = os.path.basename(f)[:8]
        title = None
        try:
            fh = open(f, encoding="utf-8")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                role = rec.get("type")
                if role not in ("user", "assistant"):
                    continue
                for t in texts(rec):
                    if role == "user" and title is None and t and not t.startswith(SKIP):
                        title = t[:60].replace("\n", " ")
                    if t.startswith(SKIP) or not match_all(t, words):
                        continue
                    who = "user" if role == "user" else "Claude"
                    day = (rec.get("timestamp") or "")[:10]
                    print(f"- {day} · {sid} \"{title or '…'}\" · {who}: {snippet(t, words)}")
                    shown += 1
                    if shown >= limit:
                        return
    if not shown:
        print("nothing found")


def main():
    common.utf8_stdio()
    p = argparse.ArgumentParser()
    p.add_argument("words", nargs="+")
    p.add_argument("--days", type=int, default=0)
    p.add_argument("--limit", type=int, default=12)
    p.add_argument("--log-only", action="store_true")
    a = p.parse_args()
    root = common.project_root()
    log_rel = common.load_config(root)["files"]["log"]
    words = [w.lower() for w in a.words]
    search_log(os.path.join(root, log_rel), log_rel, words, a.limit)
    if not a.log_only:
        search_transcripts(common.transcripts_dir(root), words, a.days, a.limit)


if __name__ == "__main__":
    main()
