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


def score_signal(text: str, config: dict) -> str:
    """Score a talent move as high / medium / low based on config rules."""
    rules = config.get("signal_rules", {})
    text = text.lower()

    score = 0
    score += 2 * sum(t.lower() in text for t in rules.get("high_titles", []))
    score += sum(c.lower() in text for c in rules.get("high_companies", []))
    score -= sum(t.lower() in text for t in rules.get("low_titles", []))

    if score >= 3:
        return "high"
    if score >= 1:
        return "medium"
    return "low"
