"""Writing Move notes into the vault."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

SIGNAL_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}


def safe_filename(text: str, max_len: int = 50) -> str:
    text = re.sub(r"[^\w\s-]", "", text).strip()
    text = re.sub(r"\s+", "-", text)
    return text[:max_len]


def note_already_exists(url: str, notes: Path) -> bool:
    """Avoid duplicate notes by checking existing Move notes for the URL."""
    if not url:
        return False
    return any(url in f.read_text(encoding="utf-8") for f in notes.glob("Move - *.md"))


def create_move_note(article: dict, signal: str, notes: Path) -> Path | None:
    """Write a Move note. Returns its path, or None if it already existed."""
    title = article.get("title", "Unknown")
    body = article.get("body") or article.get("snippet") or ""
    url = article.get("url") or article.get("href") or ""
    raw_date = article.get("date") or article.get("published") or str(date.today())
    date_str = str(raw_date)[:10]

    if note_already_exists(url, notes):
        return None

    path = notes / f"Move - {date_str} - {safe_filename(title)}.md"
    emoji = SIGNAL_EMOJI.get(signal, "⚪")
    preview = body[:600].strip() if body else "See source article for details."

    path.write_text(
        f"""---
type: move
date: {date_str}
signal: {signal}
source: "{url}"
tags: [type/move, signal/{signal}]
---

# {title}

**Date:** {date_str}
**Signal:** {emoji} {signal.capitalize()}

## Summary
{preview}

## Source
[Read full article]({url})

## Links
> Connect this move to notes in your vault using wikilinks.
> Example: [[Person Name]] moved from [[Company A]] to [[Company B]] → [[Research Domain]]

---
*Auto-generated · AI Talent Tracker*
""",
        encoding="utf-8",
    )
    return path
