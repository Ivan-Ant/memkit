"""memkit Stop hook: reminds Claude to write a log entry.

If, since the log (files.log in .claude/memkit.json) was last changed, any file that git sees
as modified or new (git status, ignored files excluded) has changed, other than the log itself
and memkit's own files, the hook blocks the end of the reply once per session and asks for an entry.
No model call. Not a git repo, no log, or any error: silently skipped.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

SLACK = 60  # seconds: edits within the same minute as the entry don't count


def changed_files(root):
    out = subprocess.run(["git", "-C", root, "status", "--porcelain", "-z", "--untracked-files=all"],
                         capture_output=True, timeout=8)
    if out.returncode != 0:
        return []
    items = out.stdout.decode("utf-8", "replace").split("\0")
    files, skip_next = [], False
    for it in items:
        if skip_next:  # second half of a rename entry
            skip_next = False
            continue
        if len(it) < 4:
            continue
        code, path = it[:2], it[3:]
        if "R" in code or "C" in code:
            skip_next = True
        if "D" in code:
            continue
        files.append(path)
    return files


def main():
    common.utf8_stdio()
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    except ValueError:
        data = {}
    if data.get("stop_hook_active"):
        return
    root = common.project_root()
    if not common.enabled(root):
        return
    cfg = common.load_config(root)
    log_rel = common.norm_rel(cfg["files"]["log"])
    sid = data.get("session_id", "")
    mark = os.path.join(common.state_dir(root), ".log_reminded")
    try:
        with open(mark, encoding="utf-8") as fh:
            if fh.read().strip() == sid:
                return
    except OSError:
        pass
    try:
        log_m = os.path.getmtime(os.path.join(root, log_rel))
    except OSError:
        return
    skip = {log_rel.lower(), common.CONFIG_REL.lower()}
    best, name = 0.0, None
    for f in changed_files(root):
        fl = f.replace("\\", "/").strip('"')
        if fl.lower() in skip or fl.lower().startswith(common.STATE_REL.lower() + "/"):
            continue
        try:
            m = os.path.getmtime(os.path.join(root, fl))
        except OSError:
            continue
        if m > best:
            best, name = m, fl
    if not name or best <= log_m + SLACK:
        return
    with open(mark, "w", encoding="utf-8") as fh:
        fh.write(sid)
    print(json.dumps({
        "decision": "block",
        "reason": (
            f"{name} (and possibly other files) changed after the last entry in {log_rel}. "
            f"If the task is done, append an entry to the end of {log_rel} in the format from CLAUDE.md "
            "(with \"lesson:\" / \"mistake:\" lines if any). If the conversation is ongoing or no entry is needed, "
            "just finish the reply: this reminder won't repeat in this session."
        ),
    }, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
