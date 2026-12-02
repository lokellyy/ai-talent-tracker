"""Weekly briefing note: who gained and lost talent, what got founded, and how busy each week was."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import yaml

from .notes import parse_date

_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
_LINK = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]")
SIGNAL_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass
class MoveRecord:
    stem: str
    title: str
    date: date
    signal: str = "low"
    person: str | None = None  # note name, e.g. "Person - Jane Doe"
    from_company: str | None = None
    to_company: str | None = None
    new_title: str | None = None
    move_type: str | None = None
    source: str | None = None
    confidence: float | None = None

    @property
    def link(self) -> str:
        return f"[[{self.stem}]]"


def _link_target(value) -> str | None:
    if not value:
        return None
    m = _LINK.search(str(value))
    return m.group(1).strip() if m else None


def read_move(path: Path) -> MoveRecord | None:
    """Parse one Move note. Returns None if it has no usable date."""
    text = path.read_text(encoding="utf-8")
    meta: dict = {}
    m = _FRONTMATTER.match(text)
    if m:
        try:
            meta = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            meta = {}
    if not isinstance(meta, dict):
        meta = {}

    unknown = date.min
    when = parse_date(meta.get("date"), today=unknown)
    if when == unknown:
        return None

    heading = re.search(r"^# (.+)$", text, re.M)
    new_title = meta.get("new_title") or meta.get("role_to")
    move_type = meta.get("move_type")
    if not move_type and new_title and re.search(r"\bfounder\b", str(new_title), re.I):
        move_type = "founded"  # hand-written notes have no move_type
    signal = str(meta.get("signal") or "low").lower()
    return MoveRecord(
        stem=path.stem,
        title=heading.group(1).strip() if heading else path.stem,
        date=when,
        signal=signal if signal in SIGNAL_ORDER else "low",
        person=_link_target(meta.get("person")),
        from_company=_link_target(meta.get("from_company")),
        to_company=_link_target(meta.get("to_company")),
        new_title=new_title,
        move_type=move_type,
        source=meta.get("source"),
        confidence=meta.get("confidence"),
    )


def load_moves(notes: Path) -> list[MoveRecord]:
    moves = [m for f in notes.glob("Move - *.md") if (m := read_move(f))]
    return sorted(moves, key=lambda m: (m.date, m.stem), reverse=True)


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def summarize(moves: list[MoveRecord], start: date, end: date) -> dict:
    """Crunch the numbers for moves dated between `start` and `end` (inclusive)."""
    window = [m for m in moves if start <= m.date <= end]

    flow: dict[str, Counter] = defaultdict(Counter)
    for m in window:
        if m.to_company:
            flow[m.to_company]["gained"] += 1
        if m.from_company:
            flow[m.from_company]["lost"] += 1

    founded = [m for m in window if m.move_type == "founded" and m.to_company]

    weeks: dict[date, Counter] = {}
    w = week_start(start)
    while w <= end:
        weeks[w] = Counter()
        w += timedelta(days=7)
    for m in window:
        c = weeks.setdefault(week_start(m.date), Counter())
        c["moves"] += 1
        if m.signal == "high":
            c["high"] += 1

    return {
        "window": window,
        "flow": flow,
        "founded": founded,
        "weeks": dict(sorted(weeks.items())),
        "by_signal": {s: [m for m in window if m.signal == s] for s in SIGNAL_ORDER},
    }


def _describe(m: MoveRecord) -> str:
    """One line for a move: the extracted facts if we have them, else the headline."""
    if m.person:
        parts = [f"[[{m.person}]]"]
        if m.move_type == "founded" and m.to_company:
            parts.append(f"founded [[{m.to_company}]]")
            if m.from_company:
                parts.append(f"(ex-[[{m.from_company}]])")
        else:
            if m.from_company:
                parts.append(f"[[{m.from_company}]] →")
            if m.to_company:
                parts.append(f"[[{m.to_company}]]")
        if m.new_title:
            parts.append(f"as {m.new_title}")
        return f"{m.date.isoformat()} · " + " ".join(parts) + f" · {m.link}"
    return f"{m.date.isoformat()} · {m.link}"


def render(summary: dict, start: date, end: date, today: date) -> str:
    window, flow, founded, weeks = summary["window"], summary["flow"], summary["founded"], summary["weeks"]
    high, medium = summary["by_signal"]["high"], summary["by_signal"]["medium"]

    def bullets(items, cap=15):
        if not items:
            return "_None in this period._"
        lines = [f"- {_describe(m)}" for m in items[:cap]]
        if len(items) > cap:
            lines.append(f"- _…and {len(items) - cap} more_")
        return "\n".join(lines)

    if flow:
        rows = sorted(
            flow.items(),
            key=lambda kv: (-(kv[1]["gained"] - kv[1]["lost"]), -kv[1]["gained"], kv[0].lower()),
        )
        flow_table = "| Company | Gained | Lost | Net |\n|---|---|---|---|\n" + "\n".join(
            f"| [[{c}]] | {n['gained']} | {n['lost']} | {n['gained'] - n['lost']:+d} |" for c, n in rows
        )
    else:
        flow_table = "_No moves with known companies in this period._"

    if founded:
        founded_list = "\n".join(
            f"- [[{m.to_company}]], founded by [[{m.person}]]"
            + (f" (ex-[[{m.from_company}]])" if m.from_company else "")
            + f" · {m.date.isoformat()} · {m.link}"
            for m in founded
        )
    else:
        founded_list = "_None in this period._"

    # Long periods only list the weeks that had moves, to keep the table short.
    shown = weeks.items() if len(weeks) <= 12 else [(w, c) for w, c in weeks.items() if c["moves"]]
    week_table = "| Week of | Moves | High signal |\n|---|---|---|\n" + "\n".join(
        f"| {w.isoformat()} | {c['moves']} | {c['high']} |" for w, c in shown
    )

    gainers = [c for c, n in flow.items() if n["gained"] > n["lost"]]
    losers = [c for c, n in flow.items() if n["lost"] > n["gained"]]
    headline = (
        f"{len(window)} moves tracked, {len(high)} high signal, {len(founded)} new companies founded."
    )
    if gainers or losers:
        top_gain = max(gainers, key=lambda c: flow[c]["gained"] - flow[c]["lost"], default=None)
        top_loss = max(losers, key=lambda c: flow[c]["lost"] - flow[c]["gained"], default=None)
        extras = []
        if top_gain:
            extras.append(f"Biggest net gain: [[{top_gain}]].")
        if top_loss:
            extras.append(f"Biggest net loss: [[{top_loss}]].")
        headline += " " + " ".join(extras)

    return f"""---
type: briefing
date: {today.isoformat()}
period_start: {start.isoformat()}
period_end: {end.isoformat()}
moves: {len(window)}
tags: [type/briefing]
---

# Talent Briefing: {start.isoformat()} to {end.isoformat()}

{headline}

## 🔴 High Signal Moves ({len(high)})
{bullets(high)}

## 🟡 Medium Signal Moves ({len(medium)})
{bullets(medium)}

## 🔀 Talent Flow by Company
Who gained and who lost people in this period.

{flow_table}

## 🌱 New Companies Founded ({len(founded)})
{founded_list}

## 📊 Moves per Week
{week_table}

## 🤔 Open Questions
- Which companies are consistently *gaining* senior talent?
- Are any research domains heating up based on where people are moving?
- Which talent clusters look like pre-acquisition setups?

---
*Generated by AI Talent Tracker · {today.isoformat()}*
"""


def build_briefing(notes: Path, today: date | None = None, weeks: int = 4, since: date | None = None) -> Path:
    """Write `Briefings/Briefing - YYYY-MM-DD.md` covering the last `weeks` weeks (or since `since`)."""
    today = today or date.today()
    start = since or (week_start(today) - timedelta(weeks=max(weeks, 1) - 1))
    out_dir = notes / "Briefings"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = summarize(load_moves(notes), start, today)
    path = out_dir / f"Briefing - {today.isoformat()}.md"
    path.write_text(render(summary, start, today, today), encoding="utf-8")
    return path
