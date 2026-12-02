---
name: mem-init
description: Set up memkit in the current project: config .claude/memkit.json, memory files (log, handoff, backlog), a rules block in CLAUDE.md, a line in .gitignore. Run with /memkit:mem-init; re-running keeps existing files and only refreshes the config and rules block.
disable-model-invocation: true
---

# /memkit:mem-init

Setup script: `${CLAUDE_PLUGIN_ROOT}/scripts/init.py`. Below, `INIT` = that path in quotes. Run it as `python -I INIT …` from the project root.

## Steps

1. **Scan.** `python -I INIT --scan` -> JSON: project root, current config (if already set up), candidate read-only folders (`readonly_candidates`). If a config exists, its values become the "(current)" options in the questions below.

2. **Four questions in one AskUserQuestion call:**
   - **Token threshold for the "Optimization report"** (header "Threshold"): `500,000 (Recommended)` (the minimum); `800,000`; `1,000,000`. A custom value via "Other". Don't accept less than 500,000: if a smaller value is entered, say the minimum is 500,000 and ask only this again.
   - **User name for the rule texts** (header "Name"): `Skip` (rules will say "the user") and `Enter a name` with a hint to type the name via "Other".
   - **Link at the end of replies** (header "Links"): `Obsidian` (vault name = project folder name; change it in `.claude/memkit.json` -> `end_link.vault`), `VS Code`, `None`.
   - **Mode** (header "Mode"): `Propose first, act on command (Recommended)` -> `propose-first`; `Act right away` -> `act`.

3. **Protected folders.** If `readonly_candidates` is not empty, ask one more AskUserQuestion (multiSelect, header "Protect"): "Which folders should be read-only?", options: the folders found (up to 4) and `None`. If there are no candidates, don't ask. The log is always append-only; don't ask about it.

4. **Run:**
   ```
   python -I INIT --threshold <N> --owner "<name or empty>" --end-link obsidian|vscode|none [--vault "<name>"] --mode propose-first|act --readonly <folders…>
   ```
   `--readonly` with no paths clears the list. Exit code 2 = threshold too low: go back to step 2 with only that question.

5. **Report** briefly: what was created (`created_files`), what happened to CLAUDE.md (`created`/`appended`/`updated`), `.gitignore`, protected paths. Remind the user that hooks take effect from the next session (status at start) and right away (guard, log reminder), that the rules find the scripts through the `memkit scripts:` line of the session-start status, so a plugin update needs no re-run, and that "how did we do X last time" questions are handled by the `memkit:history` skill.

## Done when
- `.claude/memkit.json` is written with the user's answers, threshold >= 500,000;
- the log, `HANDOFF.md`, `BACKLOG.md` exist (existing ones not overwritten);
- CLAUDE.md has exactly one block between `<!-- memkit:start -->` and `<!-- memkit:end -->`;
- `.gitignore` contains `.claude/memkit/`.

Before reporting, go through this list and say in one line "Done: all items" or what is not done and why.
