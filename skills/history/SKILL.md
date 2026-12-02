---
name: history
description: Find how something was done before in this project, from the memkit log and past Claude Code session transcripts. Use whenever the user asks "how did we do X last time", "did we already fix/try X", "when did we change X", "what did we decide about X", or wants to recall earlier work, a past error or a past decision in this project, even without naming memkit.
argument-hint: <words to search for>
---

# History search

Script: `${CLAUDE_PLUGIN_ROOT}/scripts/history.py`. Run it from the project root:

```
python -I "${CLAUDE_PLUGIN_ROOT}/scripts/history.py" <words...> [--days N] [--limit N] [--log-only]
```

It searches the project log first (entries whose text contains all the words), then this project's session transcripts (newest first, message text only). All words must match, case-insensitive.

## How to search

1. Pick 1-3 distinctive words from the question: names of files, functions, errors, tools. Common words ("fix", "file") match everything; all words must appear in one entry, so more words means fewer hits.
2. Run the script with `$ARGUMENTS` if given, otherwise with the words you picked. Start without `--days`.
3. Nothing found: retry once with fewer or different words (a synonym, the English name of the thing, a file name). Too many hits: add a word or `--days 30`.
4. Need detail behind a log hit: read only that entry (grep its heading, then Read with offset/limit), not the whole log.

## Answer

Say what was done, when (the date from the log heading or transcript), and what the outcome or lesson was. Quote the log heading so the user can find it. If the log and transcripts disagree, trust the log and mention the difference. If nothing turned up after the retry, say so plainly with the words you tried.
