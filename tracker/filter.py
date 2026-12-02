"""Keyword rules: is this article a talent move, and how much does it matter?

These rules are the whole filter in `--no-llm` mode. With the LLM on, they are a
cheap first pass so obvious non-moves never cost an API call.
"""

from __future__ import annotations

import re

MOVE_WORDS = [
    "join", "joins", "joined", "joining",
    "hire", "hires", "hired", "hiring",
    "appoint", "appoints", "appointed",
    "leave", "leaves", "left", "leaving",
    "depart", "departs", "departed", "departure",
    "resign", "resigns", "resigned", "resignation",
    "co-founder", "cofounder", "co-founded", "cofounded", "founded", "founding",
    "named as", "named head", "named chief", "steps down", "stepping down",
    "poach", "poached", "recruit", "recruits", "recruited",
    "new role", "takes over", "promoted",
]

AI_WORDS = [
    "AI", "A.I.", "artificial intelligence", "machine learning", "deep learning",
    "LLM", "language model", "neural network", "AGI",
]


def _pattern(words: list[str], ignore_case: bool = True) -> re.Pattern:
    alts = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alts})(?!\w)", re.IGNORECASE if ignore_case else 0)


_MOVE_RE = _pattern(MOVE_WORDS)
# "AI" is matched case-sensitively so words like "said" or "Thai" never count.
_AI_CASED_RE = _pattern(["AI", "A.I.", "LLM", "AGI"], ignore_case=False)
_AI_RE = _pattern([w for w in AI_WORDS if w not in {"AI", "A.I.", "LLM", "AGI"}])


def article_text(article: dict) -> str:
    title = article.get("title", "")
    body = article.get("body") or article.get("snippet") or ""
    return f"{title} {body}"


def mentions_move(text: str) -> bool:
    return bool(_MOVE_RE.search(text))


def mentions_ai(text: str, config: dict | None = None) -> bool:
    if _AI_CASED_RE.search(text) or _AI_RE.search(text):
        return True
    companies = (config or {}).get("watchlist", {}).get("companies", [])
    return bool(companies) and bool(_pattern(companies).search(text))


def is_talent_move(text: str, config: dict | None = None) -> bool:
    """True when the text has a move word and is about AI or a watchlist company."""
    return mentions_move(text) and mentions_ai(text, config)


def _level(score: int) -> str:
    if score >= 3:
        return "high"
    if score >= 1:
        return "medium"
    return "low"


def _any_word(needles: list[str], haystack: str | None) -> bool:
    return bool(haystack) and bool(needles) and bool(_pattern(needles).search(haystack))


def score_move(extraction, config: dict) -> str:
    """Score an extracted move as high / medium / low.

    Uses the fields Claude pulled out, so a headline that merely mentions
    "OpenAI" or "Director" somewhere does not inflate the score:

    - new title matches `signal_rules.high_titles`: +2
    - new title matches `signal_rules.low_titles`: -2
    - each side of the move (from / to) in `signal_rules.high_companies`: +1
    - founding a company: +2 (new companies are what investors watch for)

    3 or more is high, 1 or 2 is medium, below that is low.
    """
    rules = config.get("signal_rules", {})
    title = extraction.new_title

    score = 0
    if _any_word(rules.get("high_titles", []), title):
        score += 2
    if _any_word(rules.get("low_titles", []), title):
        score -= 2
    for company in (extraction.from_company, extraction.to_company):
        if _any_word(rules.get("high_companies", []), company):
            score += 1
    if extraction.move_type == "founded":
        score += 2
    return _level(score)


def score_signal(text: str, config: dict) -> str:
    """Score raw article text as high / medium / low (used in --no-llm mode)."""
    rules = config.get("signal_rules", {})
    text = text.lower()

    score = 0
    score += 2 * sum(t.lower() in text for t in rules.get("high_titles", []))
    score += sum(c.lower() in text for c in rules.get("high_companies", []))
    score -= sum(t.lower() in text for t in rules.get("low_titles", []))

    return _level(score)
