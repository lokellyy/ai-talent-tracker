#!/usr/bin/env python3
"""
AI Talent Tracker
─────────────────
Search for AI talent moves and build your Obsidian intelligence vault.

Usage:
  python scripts/tracker.py              → search for new talent moves
  python scripts/tracker.py --briefing   → generate a briefing note
"""

import sys
import re
import yaml
import argparse
from datetime import date
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT   = Path(__file__).parent.parent
NOTES  = ROOT / "Notes"
CONFIG = ROOT / "config.yaml"

SIGNAL_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}


# ── Config ─────────────────────────────────────────────────────────────────────
def load_config() -> dict:
    with open(CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f)


# ── Signal Scoring ─────────────────────────────────────────────────────────────
def score_signal(text: str, config: dict) -> str:
    """Score a talent move as high / medium / low based on config rules."""
    rules      = config.get("signal_rules", {})
    high_titles    = [t.lower() for t in rules.get("high_titles", [])]
    high_companies = [c.lower() for c in rules.get("high_companies", [])]
    low_titles     = [t.lower() for t in rules.get("low_titles", [])]
    text_lower = text.lower()

    score = 0
    for t in high_titles:
        if t in text_lower:
            score += 2
    for c in high_companies:
        if c in text_lower:
            score += 1
    for t in low_titles:
        if t in text_lower:
            score -= 1

    if score >= 3:
        return "high"
    elif score >= 1:
        return "medium"
    else:
        return "low"


def is_talent_move(text: str, config: dict) -> bool:
    """Check whether an article is likely about an AI talent move."""
    move_keywords = [
        "joins", "joined", "hire", "hired", "appointed", "leaves", "left",
        "departing", "departure", "founding", "co-founder", "new role",
        "named as", "head of", "takes over", "stepping down", "poached",
    ]
    ai_keywords = [
        "AI", "artificial intelligence", "machine learning",
        "deep learning", "LLM", "language model", "neural network",
    ]
    companies = config.get("watchlist", {}).get("companies", [])

    text_lower = text.lower()
    has_move = any(kw.lower() in text_lower for kw in move_keywords)
    has_ai   = any(kw.lower() in text_lower for kw in ai_keywords + companies)
    # Either a move keyword + any AI mention, or a company mention + any move keyword
    return has_move and has_ai or (has_move and any(c.lower() in text_lower for c in companies))


# ── File Helpers ───────────────────────────────────────────────────────────────
def safe_filename(text: str, max_len: int = 50) -> str:
    text = re.sub(r'[^\w\s-]', '', text).strip()
    text = re.sub(r'\s+', '-', text)
    return text[:max_len]


def note_already_exists(url: str) -> bool:
    """Avoid creating duplicate notes — check by URL in existing note content."""
    if not url:
        return False
    for f in NOTES.glob("Move - *.md"):
        if url in f.read_text(encoding="utf-8"):
            return True
    return False


# ── Note Creation ──────────────────────────────────────────────────────────────
def create_move_note(article: dict, signal: str) -> bool:
    """Write a Move note to the vault. Returns True if a new note was created."""
    title    = article.get("title", "Unknown")
    body     = article.get("body") or article.get("snippet") or ""
    url      = article.get("url") or article.get("href") or ""
    raw_date = article.get("date") or article.get("published") or str(date.today())

    # Normalize date string to YYYY-MM-DD
    try:
        date_str = str(raw_date)[:10]
    except Exception:
        date_str = str(date.today())

    if note_already_exists(url):
        return False

    filename = f"Move - {date_str} - {safe_filename(title)}.md"
    filepath  = NOTES / filename
    emoji     = SIGNAL_EMOJI.get(signal, "⚪")
    preview   = body[:600].strip() if body else "See source article for details."

    content = f"""---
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
"""

    filepath.write_text(content, encoding="utf-8")
    return True


# ── Search ─────────────────────────────────────────────────────────────────────
def run_search(config: dict):
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            print("\n❌  Missing dependency. Fix it by running:\n")
            print("    pip install ddgs pyyaml\n")
            sys.exit(1)

    queries = config.get("search", {}).get("queries", [])
    if not queries:
        print("❌  No queries found in config.yaml → search.queries")
        sys.exit(1)

    print("\n🔍  Searching for AI talent news...\n")

    seen_urls    = set()
    all_articles = []

    ddgs = DDGS()
    for query in queries:
        results = []

        # Try news search (positional arg works across all library versions)
        try:
            results = list(ddgs.news(query, max_results=20))
        except Exception:
            pass

        # Fall back to web text search if news returned nothing
        if not results:
            try:
                results = list(ddgs.text(query, max_results=20))
            except Exception as e:
                print(f"  ✗  \"{query}\"  →  {e}")
                continue

        # Normalise URL field (news uses 'url', text uses 'href')
        for r in results:
            if "href" in r and "url" not in r:
                r["url"] = r["href"]

        fresh = [r for r in results if r.get("url") not in seen_urls]
        seen_urls.update(r.get("url", "") for r in fresh)
        all_articles.extend(fresh)
        print(f"  ✓  \"{query}\"  →  {len(fresh)} results")

    print(f"\n📰  {len(all_articles)} articles found in total\n")

    if not all_articles:
        print("⚠️   No articles returned from search.")
        print("    Try running again — DuckDuckGo occasionally rate-limits requests.\n")
        return

    created   = 0
    duplicate = 0

    for article in all_articles:
        title = article.get("title", "")
        body  = article.get("body") or article.get("snippet") or ""
        text  = f"{title} {body}".lower()

        # Must mention a person movement — skip pure product/funding/general news
        move_words = [
            "joins", "joined", "join", "hires", "hired", "hire",
            "appointed", "appoints", "leaves", "left", "departs",
            "departure", "departed", "resigns", "resigned", "resignation",
            "co-founder", "cofounded", "founded", "founding",
            "named as", "named head", "steps down", "stepping down",
            "poached", "recruits", "recruited",
        ]
        if not any(w in text for w in move_words):
            continue

        signal = score_signal(text, config)

        try:
            if create_move_note(article, signal):
                emoji = SIGNAL_EMOJI.get(signal, "⚪")
                print(f"  {emoji}  {title[:72]}")
                created += 1
            else:
                duplicate += 1
        except Exception as e:
            print(f"  ⚠️  Skipped (error): {e}")

    print(f"\n✅  Done!  {created} new notes added to your vault.")
    print(f"    ({duplicate} skipped as duplicates)")
    print(f"\n👉  Open Obsidian → switch to Graph View to see your talent map.\n")


# ── Briefing ───────────────────────────────────────────────────────────────────
def run_briefing(config: dict):
    briefings_dir = NOTES / "Briefings"
    briefings_dir.mkdir(exist_ok=True)

    today         = date.today().strftime("%Y-%m-%d")
    briefing_path = briefings_dir / f"Briefing - {today}.md"

    high, medium, low = [], [], []

    for f in sorted(NOTES.glob("Move - *.md"), reverse=True):
        content    = f.read_text(encoding="utf-8")
        title_match = re.search(r'^# (.+)$', content, re.MULTILINE)
        title      = title_match.group(1) if title_match else f.stem
        link       = f"[[{f.stem}]]"

        if "signal: high"   in content:
            high.append((title, link))
        elif "signal: medium" in content:
            medium.append((title, link))
        else:
            low.append((title, link))

    total = len(high) + len(medium) + len(low)

    def fmt(items, cap=10):
        if not items:
            return "_None tracked yet._"
        return "\n".join(f"- {link}" for _, link in items[:cap])

    content = f"""---
type: briefing
date: {today}
tags: [type/briefing]
---

# Weekly Briefing — {today}

## 🔴 High Signal Moves  ({len(high)})
{fmt(high)}

## 🟡 Medium Signal Moves  ({len(medium)})
{fmt(medium)}

## 📊 At a Glance

| Metric | Count |
|--------|-------|
| High signal | {len(high)} |
| Medium signal | {len(medium)} |
| Total tracked | {total} |

## 🤔 Open Questions
- Which companies are consistently *gaining* senior talent?
- Are any research domains heating up based on where people are moving?
- Which talent clusters look like pre-acquisition setups?

---
*Generated by AI Talent Tracker · {today}*
"""

    briefing_path.write_text(content, encoding="utf-8")
    print(f"\n✅  Briefing saved:  Notes/Briefings/Briefing - {today}.md")
    print(f"    Open it in Obsidian to review your weekly summary.\n")


# ── Entry Point ────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="AI Talent Tracker — who's moving where in AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python scripts/tracker.py              search for new talent moves
  python scripts/tracker.py --briefing   generate a briefing note
        """,
    )
    parser.add_argument(
        "--briefing",
        action="store_true",
        help="generate a weekly briefing note from all tracked moves",
    )
    args = parser.parse_args()

    config = load_config()
    NOTES.mkdir(exist_ok=True)
    (NOTES / "Briefings").mkdir(exist_ok=True)

    if args.briefing:
        run_briefing(config)
    else:
        run_search(config)


if __name__ == "__main__":
    main()
