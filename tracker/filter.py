"""Keyword rules: is this article a talent move, and how much does it matter?"""

from __future__ import annotations

MOVE_WORDS = [
    "joins", "joined", "join", "hires", "hired", "hire",
    "appointed", "appoints", "leaves", "left", "departs",
    "departure", "departed", "resigns", "resigned", "resignation",
    "co-founder", "cofounded", "founded", "founding",
    "named as", "named head", "steps down", "stepping down",
    "poached", "recruits", "recruited",
]


def article_text(article: dict) -> str:
    title = article.get("title", "")
    body = article.get("body") or article.get("snippet") or ""
    return f"{title} {body}"


def mentions_move(text: str) -> bool:
    text = text.lower()
    return any(w in text for w in MOVE_WORDS)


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
