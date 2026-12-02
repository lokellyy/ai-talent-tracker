"""Writing Move, Person, and Company notes into the vault.

Move notes link to Person and Company notes with [[wikilinks]], which is what
draws the Obsidian graph. Person and Company notes are created if missing; if
they exist, a line is added under their "## Moves" heading and nothing else in
the note is touched.
"""

from __future__ import annotations

import json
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
        # Missing parts default to the 1st, so "2024-05" becomes 2024-05-01.
        parsed = date_parser.parse(str(raw).strip(), default=datetime(fallback.year, 1, 1))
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


# ── Names and links ──────────────────────────────────────────────────────────

# Characters Obsidian or the file system cannot use in a note name.
_BAD_CHARS = re.compile(r'[\\/:*?"<>|#^\[\]]')


def clean_name(text: str, max_len: int = 80) -> str:
    """Make `text` safe to use as a note name while keeping it readable."""
    text = _BAD_CHARS.sub("", text or "")
    text = re.sub(r"\s+", " ", text).strip(" .-")
    if len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0].rstrip(" .-")
    return text


def canonical_company(name: str | None, config: dict | None = None) -> str | None:
    """Map a company name through `entity_aliases.companies` in config.yaml."""
    if not name:
        return None
    aliases = ((config or {}).get("entity_aliases") or {}).get("companies") or {}
    lookup = {k.lower(): v for k, v in aliases.items()}
    return lookup.get(name.strip().lower(), name.strip())


def find_note(notes: Path, prefix: str, name: str) -> Path:
    """Return the existing note for `name` (case-insensitive) or the path a new one would use."""
    target = f"{prefix} - {clean_name(name)}.md"
    for f in notes.glob(f"{prefix} - *.md"):
        if f.name.lower() == target.lower():
            return f
    return notes / target


def link(path: Path) -> str:
    return f"[[{path.stem}]]"


def _yaml_str(value) -> str:
    # JSON strings are valid YAML, and this escapes quotes safely.
    return json.dumps(value, ensure_ascii=False)


# ── Move notes ───────────────────────────────────────────────────────────────

def move_label(extraction) -> str:
    """Readable description used in the Move note filename."""
    person, src, dst = extraction.person, extraction.from_company, extraction.to_company
    if extraction.move_type == "founded" and dst:
        return f"{person} - founds {dst}" + (f" (ex-{src})" if src else "")
    if src and dst:
        return f"{person} - {src} to {dst}"
    if dst:
        return f"{person} - joins {dst}"
    if src:
        return f"{person} - leaves {src}"
    return person


def move_sentence(extraction, person_link: str, src_link: str | None, dst_link: str | None) -> str:
    title = f" as **{extraction.new_title}**" if extraction.new_title else ""
    if extraction.move_type == "founded" and dst_link:
        lead = f"{person_link} left {src_link} to found {dst_link}" if src_link else f"{person_link} founded {dst_link}"
        return lead + title + "."
    if src_link and dst_link:
        return f"{person_link} moved from {src_link} to {dst_link}{title}."
    if dst_link:
        return f"{person_link} joined {dst_link}{title}."
    if src_link:
        return f"{person_link} left {src_link}."
    return f"{person_link} changed roles{title}."


def _unique_path(path: Path) -> Path:
    n = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}).md")
        n += 1
    return candidate


def create_move_note(
    article: dict,
    signal: str,
    notes: Path,
    seen: SeenUrls | None = None,
    extraction=None,
    config: dict | None = None,
) -> Path | None:
    """Write a Move note. Returns its path, or None if the URL was already seen.

    With an `extraction` (from the LLM) the note links the person and companies and
    the Person and Company notes are created or updated. Without one (keyword mode)
    the note holds the headline and snippet, and a Links section to fill in by hand.
    """
    notes.mkdir(parents=True, exist_ok=True)
    seen = seen if seen is not None else SeenUrls(notes)
    url = article.get("url") or article.get("href") or ""
    if url in seen:
        return None

    title = (article.get("title") or "Unknown").strip()
    body = (article.get("body") or article.get("snippet") or "").strip()
    move_date = extraction.date if extraction else None
    date_str = parse_date(move_date or article.get("date") or article.get("published")).isoformat()
    emoji = SIGNAL_EMOJI.get(signal, "⚪")
    preview = body[:600] if body else "See source article for details."

    if extraction and extraction.person:
        src = canonical_company(extraction.from_company, config)
        dst = canonical_company(extraction.to_company, config)
        extraction.from_company, extraction.to_company = src, dst
        person_path = find_note(notes, "Person", extraction.person)
        src_path = find_note(notes, "Company", src) if src else None
        dst_path = find_note(notes, "Company", dst) if dst else None
        # Use the spelling of an existing note ("john schulman" -> "John Schulman").
        extraction.person = person_path.stem.split(" - ", 1)[1]
        if src_path:
            src = extraction.from_company = src_path.stem.split(" - ", 1)[1]
        if dst_path:
            dst = extraction.to_company = dst_path.stem.split(" - ", 1)[1]
        person_link = link(person_path)
        src_link = link(src_path) if src_path else None
        dst_link = link(dst_path) if dst_path else None
        label = move_label(extraction)
    else:
        label = title

    path = _unique_path(notes / f"Move - {date_str} - {clean_name(label) or 'Untitled'}.md")

    front = [
        "---",
        "type: move",
        f"date: {date_str}",
        f"signal: {signal}",
    ]
    if extraction and extraction.person:
        front += [f"person: {_yaml_str(person_link)}"]
        if src_link:
            front += [f"from_company: {_yaml_str(src_link)}"]
        if dst_link:
            front += [f"to_company: {_yaml_str(dst_link)}"]
        if extraction.new_title:
            front += [f"new_title: {_yaml_str(extraction.new_title)}"]
        front += [f"move_type: {extraction.move_type}", f"confidence: {extraction.confidence:.2f}"]
        tags = f"[type/move, signal/{signal}, move/{extraction.move_type}]"
    else:
        tags = f"[type/move, signal/{signal}]"
    front += [f"source: {_yaml_str(url)}", f"tags: {tags}", "---"]

    lines = front + [
        "",
        f"# {title}",
        "",
        f"**Date:** {date_str}",
        f"**Signal:** {emoji} {signal.capitalize()}",
        "",
    ]
    if extraction and extraction.person:
        lines += ["## The Move", move_sentence(extraction, person_link, src_link, dst_link), ""]
    lines += ["## Summary", preview, "", "## Source", f"[{title}]({url})" if url else "_No link._", "", "## Links"]
    if extraction and extraction.person:
        lines += [" · ".join(x for x in (person_link, src_link, dst_link) if x)]
    else:
        lines += [
            "> Connect this move to notes in your vault using wikilinks.",
            "> Example: [[Person - Name]] moved from [[Company - A]] to [[Company - B]]",
        ]
    lines += ["", "---", "*Auto-generated · AI Talent Tracker*", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    seen.add(url)

    if extraction and extraction.person:
        move = link(path)
        title_part = f" as {extraction.new_title}" if extraction.new_title else ""
        add_move_to_entity(person_path, "person", extraction.person,
                           f"- {date_str}: {move_sentence(extraction, extraction.person, src_link, dst_link)} · {move}")
        if src_path:
            add_move_to_entity(src_path, "company", src, f"- {date_str}: lost {person_link} · {move}")
        if dst_path:
            verb = "founded by" if extraction.move_type == "founded" else "gained"
            add_move_to_entity(dst_path, "company", dst, f"- {date_str}: {verb} {person_link}{title_part} · {move}")
    return path


# ── Person and Company notes ─────────────────────────────────────────────────

def add_move_to_entity(path: Path, kind: str, name: str, line: str) -> None:
    """Add `line` under the "## Moves" (or "## Career Moves") heading of a note.

    Creates a small note if none exists. Existing text is never changed or
    removed: the line is inserted at the end of the Moves section, or a new Moves
    section is appended to the end of the note.
    """
    move_link = re.search(r"\[\[Move - [^\]]+\]\]", line)
    if not path.exists():
        path.write_text(
            "\n".join([
                "---",
                f"type: {kind}",
                f"tags: [type/{kind}]",
                "---",
                "",
                f"# {name}",
                "",
                "## Moves",
                line,
                "",
            ]),
            encoding="utf-8",
        )
        return

    text = path.read_text(encoding="utf-8")
    if move_link and move_link.group(0) in text:
        return  # already listed

    heading = re.search(r"^## (?:Career )?Moves[ \t]*$", text, re.M)
    if heading:
        nxt = re.search(r"^#{1,2} ", text[heading.end():], re.M)
        end = heading.end() + nxt.start() if nxt else len(text)
        section = text[:end].rstrip("\n")
        text = section + "\n" + line + "\n" + ("\n" + text[end:] if nxt else "")
    else:
        text = text.rstrip("\n") + "\n\n## Moves\n" + line + "\n"
    path.write_text(text, encoding="utf-8")
