"""CSV export of every Move note, for people who do not use Obsidian."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from .briefing import load_moves

COLUMNS = [
    "date", "person", "from_company", "to_company", "new_title",
    "move_type", "signal", "confidence", "source", "note",
]


def _plain(note_name: str | None) -> str:
    """'Company - OpenAI' -> 'OpenAI'."""
    if not note_name:
        return ""
    return note_name.split(" - ", 1)[1] if " - " in note_name else note_name


def export_csv(notes: Path, out: Path, since: date | None = None) -> int:
    """Write all Move notes (optionally only those on or after `since`) to `out`. Returns the row count."""
    moves = [m for m in load_moves(notes) if since is None or m.date >= since]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for m in moves:
            writer.writerow({
                "date": m.date.isoformat(),
                "person": _plain(m.person),
                "from_company": _plain(m.from_company),
                "to_company": _plain(m.to_company),
                "new_title": m.new_title or "",
                "move_type": m.move_type or "",
                "signal": m.signal,
                "confidence": "" if m.confidence is None else m.confidence,
                "source": m.source or "",
                "note": m.stem,
            })
    return len(moves)
