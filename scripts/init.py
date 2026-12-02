"""Sets up memkit in a project (called by the /mem-init skill).

  python -I init.py --scan
      JSON: project root, current config (if any), candidates for protected.readonly.
  python -I init.py --threshold N [--owner NAME] [--end-link obsidian|vscode|none] [--vault NAME]
                    [--mode propose-first|act] [--readonly path ...] [--root DIR]
      Writes .claude/memkit.json (keeping other fields), creates missing memory files from templates,
      inserts or updates the rules block in CLAUDE.md between markers, adds .claude/memkit/ to .gitignore.
      A threshold below 500,000 is rejected (exit code 2).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(PLUGIN, "scripts").replace("\\", "/")
TEMPLATES = os.path.join(PLUGIN, "templates")
START, END = "<!-- memkit:start -->", "<!-- memkit:end -->"
GITIGNORE_LINE = ".claude/memkit/"
CANDIDATES = ("raw", "sources", "source", "originals", "vendor", "third_party", "archive", "archives",
              "references", "data/raw")


def scan(root):
    found = [c + "/" for c in CANDIDATES if os.path.isdir(os.path.join(root, c))]
    cfg_path = os.path.join(root, common.CONFIG_REL)
    current = None
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding="utf-8") as fh:
            current = json.load(fh)
    return {"root": root, "config": current, "readonly_candidates": found}


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def build_block(cfg):
    f = cfg["files"]
    owner = cfg["owner_name"].strip() or "the user"
    text = read(os.path.join(TEMPLATES, "claude-block.md"))
    text = (text.replace("{SCRIPTS}", SCRIPTS).replace("{LOG}", f["log"]).replace("{HANDOFF}", f["handoff"])
            .replace("{BACKLOG}", f["backlog"]).replace("{OWNER}", owner)
            .replace("{THRESHOLD}", common.fmt(cfg["token_threshold"])))
    extra = []
    if cfg["mode"] == "propose-first":
        extra.append("### Plan first, act on command\n"
                     f"When asked \"how do I do this?\", explain the plan and wait; act only on an explicit go-ahead from {owner}.")
    link = cfg.get("end_link") or {}
    if link.get("type") == "obsidian":
        vault = link.get("vault") or os.path.basename(cfg["_root"])
        from urllib.parse import quote
        extra.append("### Link at the end of the reply\n"
                     "When a page was created or updated (or the reply is about one), the last line of the reply is "
                     "a clickable link: `[Title](obsidian://open?vault="
                     f"{quote(vault)}&file=<URL-encoded path without .md>)`. Several pages: one link each.")
    elif link.get("type") == "vscode":
        extra.append("### Link at the end of the reply\n"
                     "When a file was created or updated (or the reply is about one), the last line of the reply is "
                     "a clickable link: `[Title](vscode://file/<absolute path with />)`. Several files: one link each.")
    if extra:
        text = text.rstrip("\n") + "\n\n" + "\n\n".join(extra) + "\n"
    return f"{START}\n{text.rstrip()}\n{END}\n"


def update_claude_md(root, block):
    path = os.path.join(root, "CLAUDE.md")
    cur = read(path) if os.path.exists(path) else ""
    if START in cur and END in cur and cur.index(START) < cur.index(END):
        a, b = cur.index(START), cur.index(END) + len(END)
        rest = cur[b:]
        new = cur[:a] + block.rstrip("\n") + (rest if rest.startswith("\n") else "\n" + rest)
        state = "updated"
    else:
        new = (cur.rstrip("\n") + "\n\n" if cur.strip() else "") + block
        state = "appended" if cur.strip() else "created"
    write(path, new)
    return state


def update_gitignore(root):
    path = os.path.join(root, ".gitignore")
    cur = read(path) if os.path.exists(path) else ""
    if any(l.strip() in (GITIGNORE_LINE, GITIGNORE_LINE.rstrip("/")) for l in cur.splitlines()):
        return "already present"
    write(path, (cur if cur.endswith("\n") or not cur else cur + "\n") + GITIGNORE_LINE + "\n")
    return "added"


def main():
    common.utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--root")
    ap.add_argument("--threshold", type=int)
    ap.add_argument("--owner", default=None)
    ap.add_argument("--end-link", choices=["obsidian", "vscode", "none"], default=None)
    ap.add_argument("--vault", default=None)
    ap.add_argument("--mode", choices=["propose-first", "act"], default=None)
    ap.add_argument("--readonly", nargs="*", default=None)
    a = ap.parse_args()
    root = os.path.abspath(a.root) if a.root else common.project_root()

    if a.scan:
        print(json.dumps(scan(root), ensure_ascii=False, indent=1))
        return 0
    if a.threshold is None:
        print("--threshold is required", file=sys.stderr)
        return 2
    if a.threshold < common.MIN_THRESHOLD:
        print(f"threshold {a.threshold} is below the minimum {common.MIN_THRESHOLD}: rejected", file=sys.stderr)
        return 2

    cfg_path = os.path.join(root, common.CONFIG_REL)
    stored = {}
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding="utf-8") as fh:
            stored = json.load(fh)
    cfg = common.merge(common.DEFAULTS, stored)
    cfg["token_threshold"] = a.threshold
    if a.owner is not None:
        cfg["owner_name"] = a.owner
    if a.mode:
        cfg["mode"] = a.mode
    if a.end_link:
        cfg["end_link"] = {"type": a.end_link,
                           "vault": (a.vault or os.path.basename(root)) if a.end_link == "obsidian" else ""}
    if a.readonly is not None:
        cfg["protected"]["readonly"] = [common.norm_rel(p) for p in a.readonly if p.strip()]
    log_rel = common.norm_rel(cfg["files"]["log"])
    if log_rel not in cfg["protected"]["append_only"]:
        cfg["protected"]["append_only"].append(log_rel)
    write(cfg_path, json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")

    created = []
    for key, tpl in (("log", "log.md"), ("handoff", "HANDOFF.md"), ("backlog", "BACKLOG.md")):
        p = os.path.join(root, cfg["files"][key])
        if not os.path.exists(p):
            write(p, read(os.path.join(TEMPLATES, tpl)))
            created.append(cfg["files"][key])
    common.state_dir(root)
    claude_state = update_claude_md(root, build_block(dict(cfg, _root=root)))
    gi = update_gitignore(root)
    print(json.dumps({"config": common.CONFIG_REL, "created_files": created, "claude_md": claude_state,
                      "gitignore": gi, "protected": cfg["protected"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
