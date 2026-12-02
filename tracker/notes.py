"""Writing Move notes into the vault."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from pathlib import Path

from dateutil import parser as date_parser

SIGNAL_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}
INDEX_DIR = Path(".tracker")


def parse_date(raw, today: date | None = None) -> date:
    """Turn whatever date a search result has into a `date`, or fall back to today.

    Handles ISO strings, "Nov 20, 2026", epoch seconds, and datetime objects.
    Junk like "Opinion15" falls back to today instead of ending up in a filename.
    """
    fallback = today or date.today()
    if raw is None or raw == "":
        return fallback
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(raw, tz=timezone.utc).date()
        except (OverflowError, OSError, ValueError):
            return fallback
    try:
        parsed = date_parser.parse(str(raw).strip())
    except (ValueError, OverflowError, TypeError):
        return fallback
    # A bare "15" parses as the 15th of this month; require a real year.
    if not re.search(r"\d{4}", str(raw)):
        return fallback
    return parsed.date()


class SeenUrls:
    """Index of article URLs that already have a Move note.

    Stored as one URL per line in `<notes>/.tracker/seen_urls.txt` (Obsidian
    ignores dot folders). If the file is missing it is rebuilt once from the
    `source:` lines of existing Move notes.

    A second index (`rejected_urls.txt`) remembers articles the LLM said were not
    moves, so they are not sent to the API again on the next run.
    """

    def __init__(self, notes: Path, name: str = "seen_urls.txt", rebuild: bool = True):
        self.path = notes / INDEX_DIR / name
        if self.path.exists():
            self.urls = {u for u in self.path.read_text(encoding="utf-8").splitlines() if u}
        elif not rebuild:
            self.urls = set()
        else:
            self.urls = set()
            for f in notes.glob("Move - *.md"):
                m = re.search(r'^source:\s*"?([^"\n]+)"?\s*$', f.read_text(encoding="utf-8"), re.M)
                if m:
                    self.urls.add(m.group(1).strip())
            if self.urls:
                self._save()

    def __contains__(self, url: str) -> bool:
        return bool(url) and url in self.urls

    def add(self, url: str) -> None:
        if url and url not in self.urls:
            self.urls.add(url)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(url + "\n")

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("".join(u + "\n" for u in sorted(self.urls)), encoding="utf-8")


def safe_filename(text: str, max_len: int = 50) -> str:
    text = re.sub(r"[^\w\s-]", "", text).strip()
    text = re.sub(r"\s+", "-", text)
    return text[:max_len]


def create_move_note(
    article: dict,
    signal: str,
    notes: Path,
    seen: SeenUrls | None = None,
    move_date: str | None = None,
) -> Path | None:
    """Write a Move note. Returns its path, or None if the URL was already seen.

    `move_date` (for example from the LLM) wins over the article's publish date.
    """
    title = article.get("title", "Unknown")
    body = article.get("body") or article.get("snippet") or ""
    url = article.get("url") or article.get("href") or ""
    date_str = parse_date(move_date or article.get("date") or article.get("published")).isoformat()

    seen = seen if seen is not None else SeenUrls(notes)
    if url in seen:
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
    seen.add(url)
    return path
