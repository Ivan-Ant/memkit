## memkit: project memory and token savings

Project memory is plain files under git. Settings: `.claude/memkit.json` (re-running `/memkit:mem-init` updates this block). memkit scripts (`<memkit scripts>` below): the folder on the `memkit scripts:` line of the project status at session start; it stays current after plugin updates. If that line is missing, use `{SCRIPTS}` (the folder at setup time).

| File | Contents |
|---|---|
| `{LOG}` | Log: append only, newest entries at the bottom |
| `{HANDOFF}` | Unfinished work to continue + "Failed attempts (do not repeat)" |
| `{BACKLOG}` | Deferred work: what is not done, why, possible solution, cost, value, status |

### Log
After every work task (file edits, research, commands), append an entry to the end of `{LOG}`:

```
## [YYYY-MM-DD] type | title
- created: what was created
- updated: what was changed
- notes: what is worth remembering
- lesson: what to repeat next time (optional, one per line)
- mistake: what went wrong and why (optional, one per line)
```

Type is a short word (feature, fix, refactor, research, schema, query…). Existing log text is never changed (a hook enforces this); the one exception is "(not implemented)" -> "(implemented: what changed)".

### Handoff and backlog
- `{HANDOFF}`: state of unfinished work, the next step, and the "Failed attempts (do not repeat)" section: what was tried, why it didn't work, what works instead. Add to it every time an approach fails; read it before continuing work from the note.
- `{BACKLOG}`: whenever something is left undone or is waiting for a decision from {OWNER}, add an entry `## N. Title` with the lines `- status: open`, `- added: YYYY-MM-DD`, what is not done and why, possible solution, cost, value. Numbers are never reused. When an entry is done or rejected, remove it from the backlog and record the result in the log.

### Large files in three steps
Never read `{LOG}`, `{BACKLOG}` or other long notes in full: first the headings (`grep "^## "`), then only the 1-2 entries you need (Read with offset/limit or `sed -n`), then follow their links if needed.

### Scripts and batches of edits
- Write any script longer than a few lines to a file in the scratchpad with Write and run it with `python -I <file>`, not as a heredoc in Bash (quotes and apostrophes in the text break heredocs).
- Several edits to rule or skill files: one script with all replacements (`assert s.count(old)==1` for each), then one grep summary; no separate Reads or checks between replacements.
- Setup tasks (scripts, hooks, rules): first all the files, then one test script that checks each item separately (each in its own try/except) and prints a short summary with all failures together.
- Output of a single command: no more than ~25 KB; save anything larger to a file and read it in parts.

### Done when
Start a large task without a skill (refactoring, research, a new script) with a line "Done when: …" (2-5 checkable items) and check it at the end: "Done: all items" or which items are not done and why. Never skip an unfinished item silently.

### Token report
At the end of every work task, run `python -I "<memkit scripts>/token_report.py"` (counts from the last prompt by {OWNER}; if the task started several messages ago, use `--task N`, `--list` shows prompts with numbers; `--since`/`--until` for manual bounds). Put one number in the reply: "**Tokens for this task: N**". The breakdown (`--details`) only on request. Not for conversation, short answers or questions without work.

**Task above {THRESHOLD} tokens** (the script prints the reminder itself): right after the token line, add an "Optimization report" block with six lists: what can be optimized universally (for future tasks of this kind) · pros · cons · how to fix the cons · real value (expected savings in tokens or time, effect on quality) · mistakes caused by this rule (or "none"). Record these points briefly in the log as `## [YYYY-MM-DD] schema | Optimization report: <task> (not implemented)` and end the reply with the line "💡 To save tokens, switch to a new chat. Start with: "implement the optimization from {LOG} dated <date>"". None of this becomes a rule without approval from {OWNER}; it is implemented in a new chat, after which the entry is marked "(implemented: what changed)".

### New chat to save tokens
When a large task is finished, or a new message opens an unrelated topic in a long session, end the reply with the line:

> 💡 To save tokens, switch to a new chat. Start with: "<one phrase to continue from>"

The phrase names the command and what to continue; the state lives in `{LOG}`, `{HANDOFF}` and `{BACKLOG}`, so nothing is lost. Not for short answers and not in the middle of a conversation.

### Fact checking
Before stating a fact about a person, company, product or event (status, dates, teams, deals, numbers), check it online and give a link. Say plainly what you couldn't verify. From memory: only stable definitions, not things that change.

### How did we do it last time…
For questions like "how did we do X last time…", first run `python -I "<memkit scripts>/history.py" <words> [--days N] [--log-only]` (or the `memkit:history` skill): it searches the log, then this project's session transcripts.
