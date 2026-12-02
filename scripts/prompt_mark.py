"""memkit UserPromptSubmit hook: records the UTC time of every user prompt for token_report.py.

One line in .claude/memkit/.prompts.log: <ISO UTC>\t<session_id>\t<first 60 chars of the prompt>.
The .claude/memkit/ folder is in .gitignore; the last 300 lines are kept. Prints nothing to the chat.
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

KEEP = 300


def main():
    common.utf8_stdio()
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    root = common.project_root()
    if not common.enabled(root):
        return
    log = os.path.join(common.state_dir(root), ".prompts.log")
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    sid = data.get("session_id", "")
    text = " ".join((data.get("prompt") or "").split())[:60].replace("\t", " ")
    lines = []
    if os.path.exists(log):
        with open(log, encoding="utf-8") as fh:
            lines = fh.read().splitlines()[-(KEEP - 1):]
    lines.append(f"{ts}\t{sid}\t{text}")
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
