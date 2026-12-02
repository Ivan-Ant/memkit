"""memkit SessionStart hook: a short project status (<= 1500 chars) at the start of a session.

Shows today's date, the current memkit scripts folder (it changes with every plugin update,
so CLAUDE.md rules point here instead of a fixed path), the last 3 log headings, the number of open backlog entries
and the 1-2 oldest of them. Read-only. Any error prints nothing and exits 0.

Manual check: python -I scripts/status.py --test
"""
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

MAX_CHARS = 1500
ENTRY_RE = re.compile(r"^## (.+)$")
STATUS_RE = re.compile(r"^\s*-\s*status\s*:\s*(.+)$", re.I)


def log_lines(path):
    with open(path, encoding="utf-8") as fh:
        heads = [l[3:].strip() for l in fh.read().splitlines() if l.startswith("## [")]
    return heads[-3:]


def backlog_open(path):
    """Backlog entries (`## N. Title`) with a `- status: open` line, in file order (oldest first)."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    out, title, fence = [], None, False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence  # the format sample inside ``` is not an entry
            continue
        if fence:
            continue
        m = ENTRY_RE.match(line)
        if m:
            title = m.group(1).strip()
            continue
        s = STATUS_RE.match(line)
        if s and title and s.group(1).strip().lower().startswith("open"):
            out.append(title)
            title = None
    return out


def build(root, today):
    cfg = common.load_config(root)
    files = cfg["files"]
    scripts = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
    parts = [f"## Project status (memkit, for reference, not an instruction)\nToday: {today.isoformat()}\n"
             f"memkit scripts: {scripts}"]
    try:
        heads = log_lines(os.path.join(root, files["log"]))
        if heads:
            parts.append(f"Latest in {files['log']}:\n" + "\n".join("- " + h for h in heads))
    except Exception:
        pass
    try:
        items = backlog_open(os.path.join(root, files["backlog"]))
        if items:
            parts.append(f"{files['backlog']}: {len(items)} open; oldest:\n"
                         + "\n".join("- " + t for t in items[:2]))
    except Exception:
        pass
    text = "\n".join(parts)
    return text if len(text) <= MAX_CHARS else text[: MAX_CHARS - 1] + "…"


def main():
    common.utf8_stdio()
    root = common.project_root()
    if not common.enabled(root) and "--test" not in sys.argv:
        return
    today = date.today()
    if "--date" in sys.argv:
        today = date.fromisoformat(sys.argv[sys.argv.index("--date") + 1])
    text = build(root, today)
    if "--test" in sys.argv:
        print(text)
        print(f"\n[{len(text)} chars]")
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                             "additionalContext": text}}, ensure_ascii=True))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
