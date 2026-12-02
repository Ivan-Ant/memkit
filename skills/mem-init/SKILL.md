---
name: mem-init
description: Set up memkit in the current project: config .claude/memkit.json, memory files (log, handoff, backlog), a rules block in CLAUDE.md, a line in .gitignore. Run with /memkit:mem-init; re-running keeps existing files and only refreshes the config and rules block.
disable-model-invocation: true
---

# /memkit:mem-init

Setup script: `${CLAUDE_PLUGIN_ROOT}/scripts/init.py`. Below, `INIT` = that path in quotes. Run it as `python -I INIT …` from the project root.

## Steps

1. **Scan.** `python -I INIT --scan` -> JSON: project root, current config (if already set up). If a config exists, its values become the "(current)" options in the questions below. Ignore `readonly_candidates`: protected folders are not asked about.

2. **Three questions in one AskUserQuestion call** (the user's name is not asked: rules say "the user"):
   - **Token threshold** (header "Threshold"). Question: "After how many tokens per task should I show an optimization report (where the tokens went and how to save them)?" Options: `500,000 (Recommended)` — "The report shows up more often; fits most projects"; `800,000` — "The report only for large tasks". Any other value the user types via "Other". Don't accept less than 500,000: if a smaller value is entered, say the minimum is 500,000 and ask only this again.
   - **Link at the end of replies** (header "Links"). Question: "Add a link at the end of the reply that opens the changed file?" Options: `None (Recommended)` — "No links"; `VS Code` — "Opens the file in VS Code"; `Obsidian` — "Opens the file in the Obsidian vault; vault name = project folder name" (change it in `.claude/memkit.json` -> `end_link.vault`).
   - **Mode** (header "Mode"). Question: "When you ask \"how do I do this?\", what should Claude do?" Options: `Show the plan (Recommended)` — "Explains the plan and waits for a go-ahead; direct requests are done right away" -> `propose-first`; `Do it right away` — "Claude does it right away" -> `act`.

3. **Run:**
   ```
   python -I INIT --threshold <N> --end-link obsidian|vscode|none [--vault "<name>"] --mode propose-first|act
   ```
   Never pass `--readonly`: without it the protected list in the config stays as it is (empty for a new project). Exit code 2 = threshold too low: go back to step 2 with only that question.

4. **Report** briefly: what was created (`created_files`), what happened to CLAUDE.md (`created`/`appended`/`updated`), `.gitignore`. Mention in one line that folders can be protected from edits by adding them to `.claude/memkit.json` -> `protected.readonly`. Remind the user that hooks take effect from the next session (status at start) and right away (guard, log reminder), that the rules find the scripts through the `memkit scripts:` line of the session-start status, so a plugin update needs no re-run, and that "how did we do X last time" questions are handled by the `memkit:history` skill.

## Done when
- `.claude/memkit.json` is written with the user's answers, threshold >= 500,000;
- the log, `HANDOFF.md`, `BACKLOG.md` exist (existing ones not overwritten);
- CLAUDE.md has exactly one block between `<!-- memkit:start -->` and `<!-- memkit:end -->`;
- `.gitignore` contains `.claude/memkit/`.

Before reporting, go through this list and say in one line "Done: all items" or what is not done and why.
