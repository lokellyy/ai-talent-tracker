# CLAUDE.md: AI Talent Tracker

Hand-off notes for Claude Code. Read this first.

## What this is
An Obsidian vault plus one Python script (`scripts/tracker.py`). The script searches news for AI talent moves and writes Markdown notes to `Notes/`. Config is in `config.yaml`. The owner is Liam, a Notre Dame finance + CS student and VC scout. This repo is part of his public GitHub portfolio, so code quality and the README matter.

## Known problems (fix these first)
1. **No entity extraction.** Move notes only hold the article title and snippet. Nobody records who moved, from where, to where. The `## Links` section is left for the user to fill in by hand, so the graph stays empty unless he does it.
2. **Loose filtering.** Articles like "OpenAI has 4 big challenges..." got saved as moves. `is_talent_move()` is defined but never called; `run_search()` uses its own inline keyword list instead.
3. **Fragile dates.** `create_move_note()` takes the first 10 characters of whatever date field exists. One note came out as `Move - Opinion15 - ...`. Parse with `datetime`/`dateutil` and fall back to today.
4. **Filename style mismatch.** README says `Move - YYYY-MM - ...` but the script writes `Move - YYYY-MM-DD - <slug>`. Pick one.
5. Dedupe reads every Move note on every article (fine now, slow later). Keep an index of seen URLs.

## Build plan (in order)
1. Restructure into a small package: `tracker/` with `search.py`, `filter.py`, `extract.py`, `notes.py`, `briefing.py`, `cli.py`. Keep `python scripts/tracker.py` working as a thin wrapper.
2. Add `extract.py`: for each candidate article, call an LLM (Anthropic API, key from `ANTHROPIC_API_KEY` env var, never committed) and return JSON: `{is_move, person, from_company, to_company, new_title, date, confidence}`. Use it as the real filter too. Allow a `--no-llm` mode that keeps today's keyword behavior.
3. Write Move notes with real wikilinks: `[[Person - X]] moved from [[Company - A]] to [[Company - B]]`. Create or update Person and Company notes (append a "Moves" list, do not overwrite user text).
4. Score signal using the extracted title and companies instead of raw text matching.
5. Briefing: group by company gained and lost talent, list new companies founded, show counts per week.
6. Tests with `pytest` for filtering, scoring, date parsing, and note writing (use temp dirs, mock search and LLM calls).
7. Optional: `--since` flag, CSV export, GitHub Action for a weekly run.

## Rules
- Never commit API keys. Use `.env` (already gitignored) and add a `.env.example`.
- Do not delete or rewrite existing notes in `Notes/`; they are sample data.
- Keep `config.yaml` as the single place users customize behavior.
- Update README.md when features change. Plain, simple language. No em dashes.
