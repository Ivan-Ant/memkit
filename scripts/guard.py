"""memkit PreToolUse hook: protects files and folders listed in .claude/memkit.json -> protected.

readonly (folders ending in "/" or files):
  - Edit, MultiEdit, NotebookEdit are blocked;
  - Write is blocked if the file already exists (new files may be created, existing ones not overwritten);
  - shell commands that delete, move or rewrite the path (rm, mv, sed -i, truncate,
    > and >> redirects, Remove-Item, Move-Item, Rename-Item, Set-Content, Clear-Content, Out-File).
append_only (the log by default):
  - Edit/MultiEdit allowed only if no existing text is removed (inserts only);
    the one exception is the marker "(not implemented)" -> "(implemented...)";
  - Write allowed only if the new content keeps all the old content (append only);
  - shell: rm, mv, sed -i, truncate, ">" redirect (">>" append is fine),
    Remove-Item, Move-Item, Rename-Item, Set-Content, Clear-Content, Out-File without -Append are blocked.

Block: exit code 2, reason on stderr (Claude sees it). Any error in the hook itself: skip, exit 0.
"""
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

DESTRUCTIVE = (r"\b(rm|mv|rmdir|unlink|truncate|Remove-Item|Move-Item|Rename-Item|Set-Content|"
               r"Clear-Content|del|erase|ren)\b|\bsed\s+(-\w*\s+)*-i|\bsed\s+-i")


def block(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(2)


def rel(root, path):
    p = os.path.normcase(os.path.abspath(os.path.join(root, path)))
    r = os.path.normcase(os.path.abspath(root))
    if p != r and not p.startswith(r.rstrip("\\/") + os.sep):
        return None
    return p[len(r):].lstrip("\\/").replace("\\", "/")


def match(r, entries):
    """Returns the config entry that covers the relative path r."""
    for e in entries:
        e = os.path.normcase(common.norm_rel(e)).replace("\\", "/")
        if not e:
            continue
        if e.endswith("/"):
            if r == e.rstrip("/") or r.startswith(e):
                return e
        elif r == e or r.startswith(e + "/"):
            return e
    return None


def only_inserts(old, new):
    old = old.replace("(not implemented)", "(implemented)")
    new = new.replace("(not implemented)", "(implemented)")
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for tag, i1, i2, _j1, _j2 in sm.get_opcodes():
        if tag == "delete":
            return False
        if tag == "replace" and old[i1:i2].strip():
            return False
    return True


BOUND = r"(?:^|[\s\"'=/\\])"  # before the path: start, space, quote, = or path separator


def path_body(entry):
    """Regex for the path itself (no left boundary)."""
    e = common.norm_rel(entry)
    body = re.escape(e.rstrip("/")).replace("/", r"[/\\]")
    tail = r"[/\\]" if e.endswith("/") else r"(?=$|[\s\"';|&)<>])"
    return body + tail


def check_shell(cmd, prot):
    for e in prot.get("readonly") or []:
        body = path_body(e)
        if re.search(BOUND + body, cmd, re.I) and (re.search(DESTRUCTIVE, cmd, re.I)
                                                    or re.search(r">\s*[\"']?(?:\S*[/\\])?" + body, cmd, re.I)
                                                    or re.search(r"\bOut-File\b", cmd, re.I)):
            block(f"Blocked by memkit guard: \"{e}\" is read-only (.claude/memkit.json). "
                  "The command modifies, moves or deletes protected files.")
    for e in prot.get("append_only") or []:
        bare = path_body(e)
        if not re.search(BOUND + bare, cmd, re.I):
            continue
        overwrite = re.search(r"(?<![>&0-9])>(?!>)\s*[\"']?(?:\S*[/\\])?" + bare, cmd, re.I)
        outfile = re.search(r"\bOut-File\b", cmd, re.I) and not re.search(r"-Append\b", cmd, re.I)
        if re.search(DESTRUCTIVE, cmd, re.I) or overwrite or outfile:
            block(f"Blocked by memkit guard: \"{e}\" is append-only (.claude/memkit.json). "
                  "Append to the end (an Edit that only inserts, >> or Add-Content).")


def main():
    common.utf8_stdio()
    data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace") or "{}")
    root = common.project_root()
    if not common.enabled(root):
        return
    prot = common.load_config(root)["protected"]
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}

    if tool in ("Bash", "PowerShell"):
        check_shell(ti.get("command", ""), prot)
        return

    path = ti.get("file_path") or ti.get("notebook_path") or ""
    r = rel(root, path) if path else None
    if r is None:
        return
    full = os.path.join(root, path)

    e = match(r, prot.get("readonly") or [])
    if e:
        if tool in ("Edit", "MultiEdit", "NotebookEdit"):
            block(f"Blocked by memkit guard: {r} - \"{e}\" is read-only (.claude/memkit.json).")
        if tool == "Write" and os.path.exists(full):
            block(f"Blocked by memkit guard: {r} already exists and \"{e}\" is read-only. "
                  "Write a new file under another name.")
        return

    e = match(r, prot.get("append_only") or [])
    if not e:
        return
    msg = (f"Blocked by memkit guard: {r} is append-only. The edit removes or changes existing text "
           "(only inserts and \"(not implemented)\" -> \"(implemented...)\" are allowed).")
    if tool == "Edit":
        if not only_inserts(ti.get("old_string", ""), ti.get("new_string", "")):
            block(msg)
    elif tool == "MultiEdit":
        for ed in ti.get("edits") or []:
            if not only_inserts(ed.get("old_string", ""), ed.get("new_string", "")):
                block(msg)
    elif tool == "Write" and os.path.exists(full):
        with open(full, encoding="utf-8", errors="replace") as fh:
            cur = fh.read()
        if not only_inserts(cur, ti.get("content", "")):
            block(f"Blocked by memkit guard: Write overwrites {r}. Append to the end with Edit.")
    elif tool == "NotebookEdit":
        block(msg)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
