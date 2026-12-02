# AI Talent Tracker

Track who is moving where in AI. The tracker scans news for hiring and departure stories at AI labs and startups, scores each move by how much it matters, and writes everything into an Obsidian vault so you can see the talent map as a graph.

Built for venture investors: when senior researchers leave a lab, it often comes before a new company, a funding round, or an acquisition.

## What it does today

- Searches the news (DuckDuckGo) using the queries in `config.yaml`
- Asks Claude to read each likely story and pull out who moved, from where, to where, and their new title. Stories that are not a real move are dropped.
- Without an API key, `--no-llm` falls back to keyword rules
- Scores each move high, medium, or low based on title and company rules
- Writes one Markdown note per move into `Notes/`, with no duplicates
- Builds a weekly briefing in `Notes/Briefings/`

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                   # then paste your Anthropic API key into .env
python scripts/tracker.py              # find new talent moves
python scripts/tracker.py --no-llm     # same, keyword rules only (no key needed)
python scripts/tracker.py --briefing   # write this week's briefing
```

Your key stays in `.env`, which git ignores. Never put it in `config.yaml`.

Then open this folder in Obsidian ("Open folder as vault") and switch to Graph View.

## Customize

Everything lives in `config.yaml`:

- `search.queries`: what to search for
- `watchlist.companies`: companies that always count
- `llm`: turn Claude on or off, pick the model (default `claude-sonnet-5-5`), and set the minimum confidence
- `signal_rules`: which titles and companies mean high or low signal

## Note types

| Note | Naming | Example |
|---|---|---|
| Person | `Person - Full Name.md` | `Person - Ilya Sutskever.md` |
| Company | `Company - Name.md` | `Company - SSI.md` |
| Move | `Move - YYYY-MM - Description.md` | `Move - 2024-05 - Ilya Sutskever Leaves OpenAI to Found SSI.md` |
| Domain | `Domain - Name.md` | `Domain - AI Safety.md` |

Notes link with `[[wikilinks]]`, which is what draws the graph. The `Notes/` folder includes sample notes so the graph has something to show.

## Roadmap

- Pull the person, old company, new company, and role out of each article automatically, and create or update the Person and Company notes
- Tests and a scheduled weekly run
- Export to CSV or a simple dashboard for people who do not use Obsidian

## Tech

Python 3.10+, `ddgs`, `anthropic`, `pyyaml`, `python-dateutil`, Obsidian.
