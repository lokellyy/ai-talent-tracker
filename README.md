# AI Talent Tracker

Track who is moving where in AI. The tracker scans news for hiring and departure stories at AI labs and startups, uses Claude to pull out who moved and where, scores each move by how much it matters, and writes everything into an Obsidian vault so you can see the talent map as a graph.

Built for venture investors: when senior researchers leave a lab, it often comes before a new company, a funding round, or an acquisition.

![Talent flow drawn from the sample vault](docs/talent-flow.svg)

## How it works

```mermaid
flowchart LR
    A[News search<br/>DuckDuckGo] --> B[Keyword<br/>pre-filter]
    B --> C[Claude extracts<br/>person, from, to, title]
    C --> D[Signal score<br/>high / medium / low]
    D --> E[Obsidian notes<br/>Move, Person, Company]
    E --> F[Weekly briefing]
```

## Sample briefing

This is real output from `python scripts/tracker.py --briefing --since 2024-01-01` on the sample notes in this repo (trimmed):

> **8 moves tracked, 3 high signal, 2 new companies founded.** Biggest net gain: Thinking Machines Lab. Biggest net loss: OpenAI.
>
> | Company | Gained | Lost | Net |
> |---|---|---|---|
> | Anthropic | 1 | 0 | +1 |
> | SSI | 1 | 0 | +1 |
> | Thinking Machines Lab | 1 | 0 | +1 |
> | OpenAI | 0 | 3 | -3 |
>
> **New companies founded:** Thinking Machines Lab (Mira Murati, ex-OpenAI), SSI (Ilya Sutskever, ex-OpenAI)

## What it does today

- Searches the news (DuckDuckGo) using the queries in `config.yaml`
- Asks Claude to read each likely story and pull out who moved, from where, to where, and their new title. Stories that are not a real move are dropped.
- Without an API key, `--no-llm` falls back to keyword rules
- Scores each move high, medium, or low from the person's new title, the companies on both sides, and whether they founded something. The rules live in `config.yaml`
- Writes one Markdown note per move into `Notes/`, with no duplicates. Each note links the person and both companies, for example `[[Person - Jane Doe]] moved from [[Company - OpenAI]] to [[Company - Anthropic]]`
- Creates a Person and Company note the first time it sees a name. If the note already exists, it adds one line under a `## Moves` heading and leaves the rest of your writing alone
- Builds a briefing in `Notes/Briefings/` covering the last few weeks: high signal moves, a table of which companies gained and lost people, new companies founded, and how many moves happened each week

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

More options:

```bash
python scripts/tracker.py --since 2026-11-01            # skip articles older than this date
python scripts/tracker.py --briefing --since 2026-01-01 # briefing for a longer period
python scripts/tracker.py --csv                         # export every move to moves.csv
python scripts/tracker.py --csv data/moves.csv          # or to a path you choose
```

## Weekly run on GitHub

`.github/workflows/weekly.yml` runs the tracker every Monday, writes the briefing, and commits any new notes back to the repo. To use Claude there, add your key as a repository secret named `ANTHROPIC_API_KEY` (Settings, then Secrets and variables, then Actions). Without the secret it runs in `--no-llm` mode. You can also start it by hand from the Actions tab, or delete the file if you do not want it.

## Customize

Everything lives in `config.yaml`:

- `search.queries`: what to search for
- `watchlist.companies`: companies that always count
- `llm`: turn Claude on or off, pick the model (default `claude-sonnet-5-5`), and set the minimum confidence
- `briefing.weeks`: how many weeks the briefing covers
- `entity_aliases`: other names for the same company
- `signal_rules`: which titles and companies mean high or low signal

## Note types

| Note | Naming | Example |
|---|---|---|
| Person | `Person - Full Name.md` | `Person - Ilya Sutskever.md` |
| Company | `Company - Name.md` | `Company - SSI.md` |
| Move | `Move - YYYY-MM-DD - Person - From to To.md` | `Move - 2024-08-05 - John Schulman - OpenAI to Anthropic.md` |
| Domain | `Domain - Name.md` | `Domain - AI Safety.md` |

Notes link with `[[wikilinks]]`, which is what draws the graph. The `Notes/` folder includes sample notes so the graph has something to show. Some older sample notes use the `YYYY-MM` form; the tracker reads both.

In `--no-llm` mode the tracker does not know who moved, so the Move note is named after the headline and its Links section is left for you to fill in.

If the news uses different names for one company (say "DeepMind" and "Google DeepMind"), add them under `entity_aliases` in `config.yaml` so they share one note.

## Development

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```

The tests mock the news search and the Claude API, so they run offline and do not need an API key. They write to temporary folders and never touch `Notes/`.

Code layout:

| File | What it does |
|---|---|
| `tracker/search.py` | Runs the DuckDuckGo searches and removes duplicate results |
| `tracker/filter.py` | Keyword pre-filter and signal scoring |
| `tracker/extract.py` | Asks Claude who moved, from where, to where |
| `tracker/notes.py` | Writes Move, Person, and Company notes; date parsing; seen URL index |
| `tracker/briefing.py` | Builds the briefing |
| `tracker/export.py` | CSV export |
| `tracker/cli.py` | Command line options |
| `scripts/tracker.py` | Small wrapper so `python scripts/tracker.py` works |
| `docs/make_flow_svg.py` | Redraws the talent flow picture at the top of this README |

## Roadmap

- A simple dashboard for people who do not use Obsidian
- Tag each move with a research domain (safety, robotics, and so on) so the Domain notes fill in too

## Tech stack

| Part | Tool |
|---|---|
| Language | Python 3.10+ |
| Entity extraction | Claude via the `anthropic` SDK |
| News search | `ddgs` (DuckDuckGo) |
| Config and notes | `pyyaml`, `python-dateutil`, Markdown with YAML frontmatter |
| Knowledge graph | Obsidian (wikilinks and Graph View) |
| Tests and automation | `pytest`, GitHub Actions (tests on every push, optional weekly run) |
