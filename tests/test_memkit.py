"""memkit check on a temporary project: each item separately, a summary of all failures at the end.

  python -I tests/test_memkit.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(PLUGIN, "scripts")
results = []


def check(name, fn):
    try:
        fn()
        results.append((name, None))
    except Exception as e:  # noqa: BLE001
        results.append((name, f"{type(e).__name__}: {e}"))


def run(script, args=(), stdin=None, env_extra=None, cwd=None):
    env = dict(os.environ, **(env_extra or {}))
    p = subprocess.run([sys.executable, "-I", os.path.join(S, script), *args], input=(stdin or "").encode("utf-8"),
                       capture_output=True, env=env, cwd=cwd, timeout=30)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def write(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(t)


tmp = tempfile.mkdtemp(prefix="memkit-test-")
proj = os.path.join(tmp, "proj")
trans = os.path.join(tmp, "transcripts")
os.makedirs(proj)
os.makedirs(trans)
ENV = {"CLAUDE_PROJECT_DIR": proj, "MEMKIT_TRANSCRIPTS_DIR": trans}
subprocess.run(["git", "init", "-q", proj], check=True)
subprocess.run(["git", "-C", proj, "config", "user.email", "t@t"], check=True)
subprocess.run(["git", "-C", proj, "config", "user.name", "t"], check=True)
write(os.path.join(proj, "CLAUDE.md"), "# My project\n\nOwn rule.\n")
write(os.path.join(proj, "raw", "a.md"), "source\n")
write(os.path.join(proj, "src", "app.py"), "print(1)\n")


def guard(tool, ti):
    return run("guard.py", stdin=json.dumps({"tool_name": tool, "tool_input": ti}), env_extra=ENV)[0]


# --- /mem-init (init.py) ---
def t_scan():
    code, out, _ = run("init.py", ["--scan"], env_extra=ENV)
    d = json.loads(out)
    assert code == 0 and "raw/" in d["readonly_candidates"] and d["config"] is None, d


def t_low_threshold():
    code, _, err = run("init.py", ["--threshold", "400000"], env_extra=ENV)
    assert code == 2 and not os.path.exists(os.path.join(proj, ".claude", "memkit.json")), (code, err)


def t_init():
    code, out, err = run("init.py", ["--threshold", "800000", "--owner", "Tester", "--end-link", "obsidian",
                                     "--mode", "propose-first", "--readonly", "raw/"], env_extra=ENV)
    assert code == 0, err
    cfg = json.loads(read(os.path.join(proj, ".claude", "memkit.json")))
    assert cfg["token_threshold"] == 800000 and cfg["owner_name"] == "Tester", cfg
    assert cfg["end_link"] == {"type": "obsidian", "vault": "proj"}, cfg["end_link"]
    assert cfg["protected"] == {"readonly": ["raw/"], "append_only": ["log.md"]}, cfg["protected"]
    for f in ("log.md", "HANDOFF.md", "BACKLOG.md"):
        assert os.path.exists(os.path.join(proj, f)), f
    assert "Failed attempts (do not repeat)" in read(os.path.join(proj, "HANDOFF.md"))
    c = read(os.path.join(proj, "CLAUDE.md"))
    assert c.count("<!-- memkit:start -->") == 1 and c.count("<!-- memkit:end -->") == 1
    assert "Own rule." in c and "obsidian://open?vault=proj" in c and "Plan first" in c
    assert "{" + "SCRIPTS}" not in c and "800,000" in c and "Tester" in c
    assert ".claude/memkit/" in read(os.path.join(proj, ".gitignore")).splitlines()


def t_reinit():
    with open(os.path.join(proj, "log.md"), "a", encoding="utf-8") as fh:
        fh.write("\n## [2026-01-01] fix | First entry\n- notes: x\n")
    write(os.path.join(proj, "CLAUDE.md"), read(os.path.join(proj, "CLAUDE.md")) + "\nAfter the block.\n")
    code, _, err = run("init.py", ["--threshold", "500000", "--end-link", "none", "--mode", "act"], env_extra=ENV)
    assert code == 0, err
    c = read(os.path.join(proj, "CLAUDE.md"))
    assert c.count("<!-- memkit:start -->") == 1 and "After the block." in c and "Own rule." in c
    assert "obsidian://" not in c and "Plan first" not in c and "500,000" in c
    assert "First entry" in read(os.path.join(proj, "log.md"))
    cfg = json.loads(read(os.path.join(proj, ".claude", "memkit.json")))
    assert cfg["owner_name"] == "Tester" and cfg["protected"]["readonly"] == ["raw/"], cfg
    assert read(os.path.join(proj, ".gitignore")).count(".claude/memkit/") == 1


# --- SessionStart ---
def t_status():
    with open(os.path.join(proj, "BACKLOG.md"), "a", encoding="utf-8") as fh:
        fh.write("\n## 1. Old\n- status: open\n\n## 2. Closed\n- status: awaiting decision\n"
                 "\n## 3. New\n- status: open\n\n## 4. More\n- status: open\n")
    code, out, _ = run("status.py", stdin="{}", env_extra=ENV)
    ctx = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert code == 0 and len(ctx) <= 1500
    assert re.search(r"\d{4}-\d{2}-\d{2}", ctx) and "First entry" in ctx, ctx
    assert re.search(r"memkit scripts: .+/scripts\n", ctx), ctx
    assert "3 open" in ctx and "1. Old" in ctx and "3. New" in ctx and "4. More" not in ctx, ctx


def t_status_broken():
    code, out, _ = run("status.py", stdin="{}", env_extra={"CLAUDE_PROJECT_DIR": os.path.join(tmp, "nope")})
    assert code == 0 and out.strip() == "", out


def t_not_initialized():
    """No .claude/memkit.json: every hook is silent and leaves no files (plugin can stay installed globally)."""
    other = os.path.join(tmp, "plain")
    write(os.path.join(other, "log.md"), "old\n")
    subprocess.run(["git", "init", "-q", other], check=True)
    env = {"CLAUDE_PROJECT_DIR": other}
    assert run("status.py", stdin="{}", env_extra=env)[1].strip() == "", "status"
    assert run("prompt_mark.py", stdin=json.dumps({"session_id": "x", "prompt": "hi"}), env_extra=env)[0] == 0
    g = run("guard.py", stdin=json.dumps({"tool_name": "Write", "tool_input": {
        "file_path": os.path.join(other, "log.md"), "content": "new"}}), env_extra=env)
    assert g[0] == 0 and g[2].strip() == "", g
    write(os.path.join(other, "a.py"), "x\n")
    assert stop("s-plain", env=env)[1].strip() == "", "log reminder"
    assert not os.path.exists(os.path.join(other, ".claude")), "state folder created"


# --- UserPromptSubmit ---
def t_prompt_mark():
    code, out, _ = run("prompt_mark.py", stdin=json.dumps({"session_id": "sess1", "prompt": "do\tsomething  useful"}),
                       env_extra=ENV)
    lines = read(os.path.join(proj, ".claude", "memkit", ".prompts.log")).splitlines()
    assert code == 0 and out == "" and lines[-1].split("\t")[1:] == ["sess1", "do something useful"], lines


def t_prompt_bad_input():
    assert run("prompt_mark.py", stdin="not json", env_extra=ENV)[0] == 0


# --- PreToolUse guard ---
RAW_A = os.path.join(proj, "raw", "a.md")
LOG = os.path.join(proj, "log.md")
GUARD_CASES = [
    ("Edit in raw/ blocked", "Edit", {"file_path": RAW_A, "old_string": "a", "new_string": "b"}, 2),
    ("Write of existing file in raw/ blocked", "Write", {"file_path": RAW_A, "content": "x"}, 2),
    ("Write of new file in raw/ allowed", "Write", {"file_path": os.path.join(proj, "raw", "new.md"), "content": "x"}, 0),
    ("Bash rm raw/ blocked", "Bash", {"command": "rm raw/a.md"}, 2),
    ("PowerShell Remove-Item raw\\ blocked", "PowerShell", {"command": "Remove-Item raw\\a.md"}, 2),
    ("Bash > into raw/ blocked", "Bash", {"command": "echo x > raw/a.md"}, 2),
    ("Bash cat raw/ allowed", "Bash", {"command": "cat raw/a.md | head"}, 0),
    ("Edit of log by insert allowed", "Edit", {"file_path": LOG, "old_string": "- notes: x\n", "new_string": "- notes: x\n- lesson: y\n"}, 0),
    ("Edit of log with deletion blocked", "Edit", {"file_path": LOG, "old_string": "- notes: x", "new_string": "- notes: z"}, 2),
    ("Edit \"(not implemented)\" -> \"(implemented...)\" allowed", "Edit",
     {"file_path": LOG, "old_string": "Report (not implemented)", "new_string": "Report (implemented: rule X)"}, 0),
    ("MultiEdit of log with deletion blocked", "MultiEdit", {"file_path": LOG, "edits": [{"old_string": "x", "new_string": ""}]}, 2),
    ("Write rewriting the log blocked", "Write", {"file_path": LOG, "content": "new\n"}, 2),
    ("Bash >> to log allowed", "Bash", {"command": "echo '- notes: y' >> log.md"}, 0),
    ("Bash > to log blocked", "Bash", {"command": "echo y > log.md"}, 2),
    ("Bash sed -i on log blocked", "Bash", {"command": "sed -i 's/a/b/' log.md"}, 2),
    ("Bash rm changelog.md not confused with log.md", "Bash", {"command": "rm changelog.md"}, 0),
    ("Edit of a regular file allowed", "Edit", {"file_path": os.path.join(proj, "src", "app.py"), "old_string": "1", "new_string": "2"}, 0),
    ("File outside the project allowed", "Edit", {"file_path": os.path.join(tmp, "other.md"), "old_string": "a", "new_string": ""}, 0),
]


def make_guard_case(tool, ti, want):
    def t():
        got = guard(tool, ti)
        assert got == want, f"expected {want}, got {got}"
    return t


def t_guard_write_append():
    cur = read(LOG)
    assert guard("Write", {"file_path": LOG, "content": cur + "\n## [2026-01-02] fix | More\n"}) == 0


def t_guard_bad_input():
    p = subprocess.run([sys.executable, "-I", os.path.join(S, "guard.py")], input=b"{bad", capture_output=True,
                       env=dict(os.environ, **ENV))
    assert p.returncode == 0


# --- Stop log-reminder ---
def stop(sid, active=False, env=None):
    return run("log_reminder.py", stdin=json.dumps({"session_id": sid, "stop_hook_active": active}),
               env_extra=env or ENV)


def t_reminder():
    subprocess.run(["git", "-C", proj, "add", "-A"], check=True)
    subprocess.run(["git", "-C", proj, "commit", "-qm", "init"], check=True)
    code, out, _ = stop("s-clean")
    assert code == 0 and out.strip() == "", f"should not fire without changes: {out}"
    old = time.time() - 3600
    os.utime(LOG, (old, old))
    write(os.path.join(proj, "src", "app.py"), "print(2)\n")
    code, out, _ = stop("s-a")
    d = json.loads(out)
    assert code == 0 and d["decision"] == "block" and "src/app.py" in d["reason"], out
    assert stop("s-a")[1].strip() == "", "fired twice in one session"
    assert stop("s-b", active=True)[1].strip() == "", "stop_hook_active"
    write(os.path.join(proj, "src", "new.py"), "x\n")
    assert json.loads(stop("s-c")[1])["decision"] == "block", "new file not noticed"


def t_reminder_ignores_own_files():
    subprocess.run(["git", "-C", proj, "add", "-A"], check=True)
    subprocess.run(["git", "-C", proj, "commit", "-qm", "2"], check=True)
    old = time.time() - 3600
    os.utime(LOG, (old, old))
    write(LOG, read(LOG) + "\n## [2026-01-03] fix | Third\n")
    os.utime(LOG, (old, old))
    write(os.path.join(proj, ".claude", "memkit.json"), read(os.path.join(proj, ".claude", "memkit.json")))
    assert stop("s-d")[1].strip() == "", "log and config should not count"


def t_reminder_log_newer():
    write(os.path.join(proj, "src", "app.py"), "print(3)\n")
    os.utime(LOG, None)
    later = time.time() + 120
    os.utime(LOG, (later, later))
    assert stop("s-e")[1].strip() == ""


def t_reminder_not_git():
    other = os.path.join(tmp, "nogit")
    write(os.path.join(other, "log.md"), "x")
    write(os.path.join(other, ".claude", "memkit.json"), "{}")
    code, out, _ = stop("s-f", env={"CLAUDE_PROJECT_DIR": other})
    assert code == 0 and out.strip() == ""


# --- token_report.py ---
def rec(ts, mid, inp, out, model="m1"):
    return json.dumps({"type": "assistant", "timestamp": ts, "message": {"id": mid, "model": model, "usage": {
        "input_tokens": inp, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": out}}})


def t_tokens():
    write(os.path.join(trans, "sessT.jsonl"), "\n".join([
        rec("2026-01-01T00:00:00Z", "a", 999, 1),
        rec("2026-01-01T01:00:00Z", "b", 300000, 1000),
        rec("2026-01-01T01:00:00Z", "b", 300000, 1000),  # duplicate
        json.dumps({"type": "user", "timestamp": "2026-01-01T01:05:00Z", "message": {"content": "how did we deploy"}}),
    ]) + "\n")
    write(os.path.join(trans, "sessT", "subagents", "x.jsonl"), rec("2026-01-01T02:00:00Z", "c", 250000, 0) + "\n")
    with open(os.path.join(proj, ".claude", "memkit", ".prompts.log"), "a", encoding="utf-8") as fh:
        fh.write("2026-01-01T00:30:00.000Z\tsessT\tfirst\n")
    code, out, err = run("token_report.py", env_extra=ENV)
    assert code == 0 and "**Tokens for this task: 551,000**" in out, out + err
    assert "Above the 500,000 threshold" in out, out
    code, out, _ = run("token_report.py", ["--since", "2026-01-01T01:30:00Z"], env_extra=ENV)
    assert "250,000" in out and "Above the" not in out, out
    code, out, _ = run("token_report.py", ["--list"], env_extra=ENV)
    assert "1: 2026-01-01T00:30:00.000Z  first" in out, out
    code, out, _ = run("token_report.py", ["--details"], env_extra=ENV)
    assert "subagents: 250,000" in out, out


# --- history.py ---
def t_history():
    code, out, err = run("history.py", ["third"], env_extra=ENV)
    assert code == 0 and "1 entries" in out and "Third" in out, out + err
    code, out, _ = run("history.py", ["deploy"], env_extra=ENV)
    assert "user: how did we deploy" in out, out
    code, out, _ = run("history.py", ["deploy", "--log-only"], env_extra=ENV)
    assert "Sessions" not in out


# --- plugin ---
def t_manifests():
    json.loads(read(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")))
    json.loads(read(os.path.join(PLUGIN, ".claude-plugin", "marketplace.json")))
    h = json.loads(read(os.path.join(PLUGIN, "hooks", "hooks.json")))["hooks"]
    assert set(h) == {"SessionStart", "UserPromptSubmit", "PreToolUse", "Stop"}, set(h)
    for ev in h.values():
        for grp in ev:
            for hk in grp["hooks"]:
                m = re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/(scripts/\w+\.py)", hk["command"])
                assert m and os.path.exists(os.path.join(PLUGIN, m.group(1))), hk["command"]
    sk = read(os.path.join(PLUGIN, "skills", "mem-init", "SKILL.md"))
    assert sk.startswith("---\nname: mem-init\n") and "disable-model-invocation: true" in sk
    assert "${CLAUDE_PLUGIN_ROOT}/scripts/init.py" in sk
    hs = read(os.path.join(PLUGIN, "skills", "history", "SKILL.md"))
    assert hs.startswith("---\nname: history\n") and "${CLAUDE_PLUGIN_ROOT}/scripts/history.py" in hs
    assert "MultiEdit" not in h["PreToolUse"][0]["matcher"]


def t_no_personal():
    # Words to look for live in a local tests/personal_words.txt (in .gitignore), one per line.
    # Lines starting with "!" are allowed fragments. No file: the check is skipped.
    words_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "personal_words.txt")
    if not os.path.exists(words_file):
        return
    words = [w.strip() for w in read(words_file).splitlines() if w.strip() and not w.startswith("#")]
    allow = [w.strip()[1:] for w in words if w.startswith("!")]
    words = [w for w in words if not w.startswith("!")]
    if not words:
        return
    bad = re.compile("|".join(re.escape(w) for w in words), re.I)
    hits = []
    for d, subs, files in os.walk(PLUGIN):
        subs[:] = [s for s in subs if s not in (".git", "__pycache__")]
        for f in files:
            p = os.path.join(d, f)
            if p in (os.path.abspath(__file__), words_file):
                continue
            try:
                t = read(p)
            except UnicodeDecodeError:
                continue
            for a in allow:
                t = t.replace(a, "")
            hits += [f"{os.path.relpath(p, PLUGIN)}: {m.group(0)}" for m in bad.finditer(t)]
    assert not hits, hits


ALL = [("init --scan", t_scan), ("init: threshold < 500,000 rejected", t_low_threshold), ("init: all files", t_init),
       ("init: re-run", t_reinit), ("status", t_status), ("status: no project", t_status_broken),
       ("prompt-mark", t_prompt_mark), ("prompt-mark: bad input", t_prompt_bad_input)]
ALL += [("guard: " + n, make_guard_case(t, ti, w)) for n, t, ti, w in GUARD_CASES]
ALL += [("guard: Write appending to the log", t_guard_write_append), ("guard: bad input", t_guard_bad_input),
        ("log-reminder", t_reminder), ("log-reminder: own files don't count", t_reminder_ignores_own_files),
        ("log-reminder: log is newer", t_reminder_log_newer), ("log-reminder: not git", t_reminder_not_git),
        ("hooks: project without mem-init", t_not_initialized),
        ("token_report", t_tokens), ("history", t_history), ("manifests", t_manifests),
        ("nothing personal", t_no_personal)]

try:
    for n, f in ALL:
        check(n, f)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

sys.stdout.reconfigure(encoding="utf-8")
fails = [(n, e) for n, e in results if e]
print(f"Passed {len(results) - len(fails)}/{len(results)}")
for n, e in fails:
    print(f"FAIL {n}: {e[:400]}")
sys.exit(1 if fails else 0)
