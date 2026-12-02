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

**Easiest: ask Claude to do it.** Copy the text below, paste it as a message into any Claude Code session (desktop app Code tab, terminal or IDE) and send it. Claude finds the Claude Code CLI (the desktop app has one built in even when `claude` is not on PATH), installs memkit, checks Python and tells you what to do next. Approve the commands it asks to run.

```
Install the Claude Code plugin memkit for me (https://github.com/Ivan-Ant/memkit). Do all of it yourself; I only approve commands.
1. Find the Claude Code CLI: `claude` on PATH, otherwise the newest claude binary bundled with the Claude desktop app (Windows: %LOCALAPPDATA%\Claude-Data\*\claude-code\<version>\*\claude.exe; macOS: search ~/Library/Application Support/Claude for claude-code). Check it with `--version`.
2. Run: <cli> plugin install memkit --marketplace Ivan-Ant/memkit -y
   If that flag is not supported, run `<cli> plugin marketplace add Ivan-Ant/memkit` and then `<cli> plugin install memkit@ivan-ant`.
   If there is no CLI at all, add to ~/.claude/settings.json (keep everything else in it): "extraKnownMarketplaces": {"ivan-ant": {"source": {"source": "github", "repo": "Ivan-Ant/memkit"}}} and "enabledPlugins": {"memkit@ivan-ant": true}.
3. Confirm with `<cli> plugin list` that memkit@ivan-ant is enabled.
4. Check that `python --version` is 3.8 or later and that git is installed; if not, tell me how to fix it.
5. Tell me to open a new session (plugins load at session start) and run /memkit:mem-init in my project.
```

**Other ways.**

**Claude desktop app, one link.** Copy this link into your browser's address bar and open it. The Claude app opens the add-plugin dialog with memkit already filled in; confirm it there:

```
claude://claude.ai/customize/plugins/new?marketplace=https%3A%2F%2Fgithub.com%2FIvan-Ant%2Fmemkit&plugin=memkit
```

GitHub does not make `claude://` links clickable, so it has to be copied. This link format is not documented by Anthropic yet and may change. If it doesn't work, install from Settings → Plugins (the **Add** button) with `https://github.com/Ivan-Ant/memkit`, or use the project settings from [For a team](#for-a-team).

**In a terminal Claude Code session** (v2.1.275 or later; not the desktop app), one command:

```
/plugin install memkit --marketplace Ivan-Ant/memkit
```

**Terminal.** Needs the Claude Code CLI (the `claude` command). The desktop app does not install it; check with `claude --version`.

```
claude plugin marketplace add Ivan-Ant/memkit
claude plugin install memkit@ivan-ant
```

The marketplace step is needed once per machine. Restart the Claude Code session after installing.

### 3. Set it up in a project

Open the project in Claude Code and run `/memkit:mem-init`. The skill asks for the token threshold, your name, the link type and the working mode, then creates `.claude/memkit.json`, `log.md`, `HANDOFF.md`, `BACKLOG.md` and a rules block in `CLAUDE.md`.

### Updating

Ask Claude in any session: "Update the memkit plugin (memkit@ivan-ant) with the Claude Code CLI; if `claude` is not on PATH, use the one bundled with the Claude desktop app." Or update from Settings → Plugins in the desktop app. In a terminal with the Claude Code CLI:

```
claude plugin marketplace update ivan-ant
claude plugin update memkit@ivan-ant
```

No re-run is needed after updating: the `CLAUDE.md` rules take the scripts folder from the status line at session start. Run `/memkit:mem-init` again only to pick up a newer rules block.

### Uninstalling

Ask Claude: "Uninstall the memkit plugin (memkit@ivan-ant) and remove the ivan-ant marketplace with the Claude Code CLI; if `claude` is not on PATH, use the one bundled with the Claude desktop app." Or use the `...` menu next to the plugin in Settings → Plugins. In a terminal with the Claude Code CLI:

```
claude plugin uninstall memkit@ivan-ant
claude plugin marketplace remove ivan-ant
```

The memory files stay in the project. Remove the block between `<!-- memkit:start -->` and `<!-- memkit:end -->` in `CLAUDE.md` by hand.

### For a team

To have the plugin offered to everyone who opens the project, add this to the project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "ivan-ant": { "source": { "source": "github", "repo": "Ivan-Ant/memkit" } }
  },
  "enabledPlugins": { "memkit@ivan-ant": true }
}
```

### Locally, without GitHub

In a terminal with the Claude Code CLI:

```
claude plugin marketplace add "<path to the memkit folder>"
claude plugin install memkit@ivan-ant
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
- `protected.readonly`: folders ending in `/` or files; existing content can't be changed, new files can be created. `/memkit:mem-init` doesn't ask about it and keeps the list as is: add paths here by hand. `protected.append_only`: append only; the one exception is the marker "(not implemented)" -> "(implemented…)".

Re-running `/memkit:mem-init` keeps the other config fields, doesn't overwrite existing memory files and only updates the block between `<!-- memkit:start -->` and `<!-- memkit:end -->`.

## Hook behavior

Hooks only work in projects where `/memkit:mem-init` was run (`.claude/memkit.json` exists); everywhere else they do nothing and create no files, so the plugin can stay installed globally. Any hook error is a silent skip (exit 0); memkit never breaks a session. A guard block is exit code 2 with an explanation for Claude. `log_reminder` only works in a git repository; memkit's own files (`.claude/memkit/`, `.claude/memkit.json`) and the log itself don't count.

The `MEMKIT_TRANSCRIPTS_DIR` variable overrides the transcripts folder (for tests).

## Testing

`python -I tests/test_memkit.py` creates a temporary project, simulates the input of each hook and prints a summary of all failures.

Optional: list words that must never appear in the plugin (one per line, `!` prefix = allowed fragment) in `tests/personal_words.txt`. The file is in `.gitignore`; without it the check is skipped.
