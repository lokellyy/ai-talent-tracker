# AI Talent Tracker

Track who is moving where in AI. The tracker scans news for hiring and departure stories at AI labs and startups, scores each move by how much it matters, and writes everything into an Obsidian vault so you can see the talent map as a graph.

Built for venture investors: when senior researchers leave a lab, it often comes before a new company, a funding round, or an acquisition.

## What it does today

- Searches the news (DuckDuckGo) using the queries in `config.yaml`
- Keeps stories that look like a person moving roles
- Scores each move high, medium, or low based on title and company rules
- Writes one Markdown note per move into `Notes/`, with no duplicates
- Builds a weekly briefing in `Notes/Briefings/`

## Quick start

```bash
pip install -r scripts/requirements.txt
python scripts/tracker.py              # find new talent moves
python scripts/tracker.py --briefing   # write this week's briefing
```

Then open this folder in Obsidian ("Open folder as vault") and switch to Graph View.

## Customize

Everything lives in `config.yaml`:

- `search.queries`: what to search for
- `watchlist.companies`: companies that always count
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
- Tighter filtering so general AI news does not get saved as a move
- Better date handling
- Tests and a scheduled weekly run
- Export to CSV or a simple dashboard for people who do not use Obsidian

## Tech

Python 3, `ddgs`, `pyyaml`, Obsidian.
