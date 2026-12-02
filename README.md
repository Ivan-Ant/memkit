# memkit

A Claude Code plugin for project memory and token savings, built on plain files under git. No external database, no background process, no dump of observations into every session.

## What's included

| Part | What it does |
|---|---|
| SessionStart hook `status.py` | Date, the current memkit scripts folder, the last 3 log headings, the number of open backlog entries and the 1-2 oldest. Up to 1,500 characters |
| UserPromptSubmit hook `prompt_mark.py` | Time of every user prompt in `.claude/memkit/.prompts.log` (last 300 lines), for the token report |
| PreToolUse hook `guard.py` | Read-only and append-only folders/files from the config: Edit/Write/MultiEdit/NotebookEdit and shell (rm, mv, sed -i, redirects…). The log is append-only by default |
| Stop hook `log_reminder.py` | Once per session: if git sees other modified or new files since the log was last changed, asks for a log entry |
| `history` skill + `scripts/history.py` | "How did we do X last time…": searches the log, then the project's session transcripts. The skill triggers on such questions by itself |
| `scripts/token_report.py` | Tokens per task (`--task N`, `--list`, `--since`, `--until`, `--details`); above the threshold it reminds about the "Optimization report" |
| `/memkit:mem-init` skill | Asks for the token threshold, name, end-of-reply links and mode; creates the config, memory files, a rules block in CLAUDE.md and a line in `.gitignore` |

Memory files in the project (names can be changed in the config): `log.md` (the log), `HANDOFF.md` (work to continue, with a "Failed attempts (do not repeat)" section), `BACKLOG.md` (deferred work).

## Installation

### 1. Requirements

- [Claude Code](https://claude.com/claude-code) (CLI, desktop app or IDE extension).
- Python 3.8+ available as `python` on PATH. Check with `python --version`. On macOS/Linux, if you only have `python3`, install `python-is-python3` or add an alias. Standard library only, no `pip install` needed.
- Git, for installing from GitHub and for the log reminder hook.

### 2. Install the plugin

Claude Code installs plugins only from a known marketplace, so there are two steps: register this repository as a marketplace, then install the plugin from it. Pick the way that matches where you use Claude Code.

**Claude desktop app.** Typing `/plugin ...` in the app only opens Settings → Plugins; the rest of the command is ignored, so the commands below do nothing there. Install the plugin from Settings → Plugins (the **Add** button), or use the project settings from [For a team](#for-a-team).

**Terminal.** Needs the Claude Code CLI (the `claude` command). The desktop app does not install it; check with `claude --version`.

```
claude plugin marketplace add Ivan-Ant/memkit
claude plugin install memkit@memkit
```

**Inside a CLI session** (`claude` in a terminal, not the desktop app). `/plugin` accepts only one command per message, so send these as two separate messages:

```
/plugin marketplace add Ivan-Ant/memkit
```

```
/plugin install memkit@memkit
```

The marketplace step is needed once per machine. Restart the Claude Code session after installing.

### 3. Set it up in a project

Open the project in Claude Code and run `/memkit:mem-init`. The skill asks for the token threshold, your name, the link type and the working mode, then creates `.claude/memkit.json`, `log.md`, `HANDOFF.md`, `BACKLOG.md` and a rules block in `CLAUDE.md`.

### Updating

In the desktop app, update from Settings → Plugins. In a terminal with the Claude Code CLI:

```
claude plugin marketplace update memkit
claude plugin update memkit@memkit
```

No re-run is needed after updating: the `CLAUDE.md` rules take the scripts folder from the status line at session start. Run `/memkit:mem-init` again only to pick up a newer rules block.

### Uninstalling

In the desktop app, use the `...` menu next to the plugin in Settings → Plugins. In a terminal with the Claude Code CLI:

```
claude plugin uninstall memkit@memkit
claude plugin marketplace remove memkit
```

The memory files stay in the project. Remove the block between `<!-- memkit:start -->` and `<!-- memkit:end -->` in `CLAUDE.md` by hand.

### For a team

To have the plugin offered to everyone who opens the project, add this to the project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "memkit": { "source": { "source": "github", "repo": "Ivan-Ant/memkit" } }
  },
  "enabledPlugins": { "memkit@memkit": true }
}
```

### Locally, without GitHub

In a terminal with the Claude Code CLI:

```
claude plugin marketplace add "<path to the memkit folder>"
claude plugin install memkit@memkit
```

Or inside a CLI session (not the desktop app, where `/plugin` only opens Settings → Plugins), one message per command (quote the path if it contains spaces):

```
/plugin marketplace add "<path to the memkit folder>"
```

```
/plugin install memkit@memkit
```

## Config `.claude/memkit.json`

```json
{
  "owner_name": "",
  "token_threshold": 500000,
  "end_link": {"type": "none", "vault": ""},
  "mode": "propose-first",
  "files": {"log": "log.md", "handoff": "HANDOFF.md", "backlog": "BACKLOG.md"},
  "protected": {"readonly": [], "append_only": ["log.md"]}
}
```

- `token_threshold`: at least 500,000.
- `end_link.type`: `obsidian` (with `vault`), `vscode` or `none`.
- `mode`: `propose-first` (on "how do I do this?", a plan and waiting for a go-ahead) or `act`.
- `protected.readonly`: folders ending in `/` or files; existing content can't be changed, new files can be created. `protected.append_only`: append only; the one exception is the marker "(not implemented)" -> "(implemented…)".

Re-running `/memkit:mem-init` keeps the other config fields, doesn't overwrite existing memory files and only updates the block between `<!-- memkit:start -->` and `<!-- memkit:end -->`.

## Hook behavior

Any hook error is a silent skip (exit 0); memkit never breaks a session. A guard block is exit code 2 with an explanation for Claude. `log_reminder` only works in a git repository; memkit's own files (`.claude/memkit/`, `.claude/memkit.json`) and the log itself don't count.

The `MEMKIT_TRANSCRIPTS_DIR` variable overrides the transcripts folder (for tests).

## Testing

`python -I tests/test_memkit.py` creates a temporary project, simulates the input of each hook and prints a summary of all failures.

Optional: list words that must never appear in the plugin (one per line, `!` prefix = allowed fragment) in `tests/personal_words.txt`. The file is in `.gitignore`; without it the check is skipped.
