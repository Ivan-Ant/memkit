"""Shared helpers for memkit scripts: project root, config, state file paths.

Stdlib only. Scripts run as `python -I <script>`; in -I mode the script's folder is not
added to sys.path, so each script adds it itself before `import common`.
"""
import glob
import json
import os
import re

DEFAULTS = {
    "owner_name": "",
    "token_threshold": 500000,
    "end_link": {"type": "none", "vault": ""},
    "mode": "propose-first",
    "files": {"log": "log.md", "handoff": "HANDOFF.md", "backlog": "BACKLOG.md"},
    "protected": {"readonly": [], "append_only": ["log.md"]},
}
MIN_THRESHOLD = 500000
CONFIG_REL = ".claude/memkit.json"
STATE_REL = ".claude/memkit"  # state folder (in .gitignore): .prompts.log, hook markers


def project_root(start=None):
    """CLAUDE_PROJECT_DIR, else the nearest parent with .claude/memkit.json, else with .git, else cwd."""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and not start:
        return os.path.abspath(env)
    cur = os.path.abspath(start or os.getcwd())
    git_root = None
    d = cur
    while True:
        if os.path.isfile(os.path.join(d, CONFIG_REL)):
            return d
        if git_root is None and os.path.exists(os.path.join(d, ".git")):
            git_root = d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return git_root or cur


def enabled(root):
    """Hooks run only in projects set up with /memkit:mem-init (.claude/memkit.json exists)."""
    return os.path.isfile(os.path.join(root, CONFIG_REL))


def merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(root):
    try:
        with open(os.path.join(root, CONFIG_REL), encoding="utf-8") as fh:
            return merge(DEFAULTS, json.load(fh))
    except (OSError, ValueError):
        return merge(DEFAULTS, {})


def state_dir(root):
    p = os.path.join(root, STATE_REL)
    os.makedirs(p, exist_ok=True)
    return p


def norm_rel(path):
    """Relative path as a/b/c, without a leading ./"""
    p = path.replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def transcripts_dir(root):
    """~/.claude/projects/<project path with every non-alphanumeric character replaced by "-">."""
    override = os.environ.get("MEMKIT_TRANSCRIPTS_DIR")
    if override:
        return override
    base = os.path.expanduser("~/.claude/projects")
    name = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(root))
    exact = os.path.join(base, name)
    if os.path.isdir(exact):
        return exact
    for d in glob.glob(os.path.join(base, "*")):  # drive letter case may differ on Windows
        if os.path.basename(d).lower() == name.lower():
            return d
    return exact


def fmt(n):
    return f"{int(n):,}"


def utf8_stdio():
    import sys
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
