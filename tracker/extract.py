"""Pull structured move data out of an article with Claude.

For each candidate article the model returns:

    {is_move, person, from_company, to_company, new_title, move_type, date, confidence}

`is_move` and `confidence` decide whether the article is kept, so this is also the
real filter when the LLM is on. The API key is read from `ANTHROPIC_API_KEY`
(a `.env` file in the repo root works too) and is never stored in config.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from .config import ROOT

MOVE_TYPES = ["joined", "left", "founded", "promoted", "other"]

DEFAULT_LLM = {
    "model": "claude-sonnet-5-5",
    "effort": "low",
    "min_confidence": 0.6,
    "max_tokens": 1024,
}

_NULLABLE_STR = {"type": ["string", "null"]}

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "is_move": {"type": "boolean"},
        "person": _NULLABLE_STR,
        "from_company": _NULLABLE_STR,
        "to_company": _NULLABLE_STR,
        "new_title": _NULLABLE_STR,
        "move_type": {"type": "string", "enum": MOVE_TYPES},
        "date": _NULLABLE_STR,
        "confidence": {"type": "number"},
    },
    "required": [
        "is_move", "person", "from_company", "to_company",
        "new_title", "move_type", "date", "confidence",
    ],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You read news headlines and snippets for a venture investor who tracks \
where AI talent moves.

Decide whether the article reports one specific, named person changing roles: joining, \
leaving, founding a company, or being promoted or appointed. General industry news, \
funding rounds, opinion pieces, product launches, and stories about hiring trends are \
not moves, even if they mention hiring or departures.

If there are several moves, describe the most senior one.

Fields:
- is_move: true only for a specific named person's role change.
- person: full name as written, or null.
- from_company: the organization they left, or null if unknown or not stated.
- to_company: the organization they joined or founded, or null if unknown or not stated.
- new_title: their new title, or null.
- move_type: "joined", "left", "founded", "promoted", or "other".
- date: the date of the move in YYYY-MM-DD (or YYYY-MM) if the text states it, else null. \
Do not guess.
- confidence: 0 to 1, how sure you are that this is a real move and the fields are right.

Use short, common company names (for example "OpenAI", "Google DeepMind", "Anthropic"). \
Only use facts in the text."""


@dataclass
class Extraction:
    is_move: bool
    person: str | None = None
    from_company: str | None = None
    to_company: str | None = None
    new_title: str | None = None
    move_type: str = "other"
    date: str | None = None
    confidence: float = 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "Extraction":
        def clean(v):
            if isinstance(v, str):
                v = v.strip()
                return v or None
            return v

        move_type = clean(data.get("move_type")) or "other"
        try:
            confidence = float(data.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        return cls(
            is_move=bool(data.get("is_move")),
            person=clean(data.get("person")),
            from_company=clean(data.get("from_company")),
            to_company=clean(data.get("to_company")),
            new_title=clean(data.get("new_title")),
            move_type=move_type if move_type in MOVE_TYPES else "other",
            date=clean(data.get("date")),
            confidence=max(0.0, min(1.0, confidence)),
        )

    def to_dict(self) -> dict:
        return asdict(self)


class ExtractionError(RuntimeError):
    """The LLM could not be reached or returned something unusable."""


def llm_settings(config: dict) -> dict:
    return {**DEFAULT_LLM, **(config.get("llm") or {})}


def load_dotenv() -> None:
    """Load `.env` from the repo root if python-dotenv is installed. Never overrides real env vars."""
    try:
        from dotenv import load_dotenv as _load
    except ImportError:
        return
    _load(ROOT / ".env", override=False)


def make_client():
    """Create an Anthropic client. Credentials come from the environment, never from config."""
    load_dotenv()
    try:
        import anthropic
    except ImportError as e:
        raise ExtractionError("The anthropic package is missing. Run: pip install -r requirements.txt") from e
    return anthropic.Anthropic()


def _user_message(article: dict) -> str:
    return (
        f"Title: {article.get('title', '')}\n"
        f"Source: {article.get('source', '')}\n"
        f"Published: {article.get('date') or article.get('published') or 'unknown'}\n"
        f"Snippet: {article.get('body') or article.get('snippet') or ''}"
    )


def extract_move(article: dict, config: dict, client=None) -> Extraction:
    """Ask Claude whether `article` is a talent move and pull out the details.

    Raises ExtractionError on API failures so the caller can decide to skip the
    article or stop the run.
    """
    settings = llm_settings(config)
    client = client or make_client()

    try:
        response = client.beta.messages.create(
            model=settings["model"],
            max_tokens=int(settings["max_tokens"]),
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": _user_message(article)}],
            output_config={
                "effort": settings["effort"],
                "format": {"type": "json_schema", "schema": SCHEMA},
            },
            # If a safety classifier declines, retry on Anthropic's recommended fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except Exception as e:  # anthropic.APIError and network errors
        raise ExtractionError(f"{type(e).__name__}: {e}") from e

    if getattr(response, "stop_reason", None) == "refusal":
        return Extraction(is_move=False)

    text = next((b.text for b in response.content if getattr(b, "type", None) == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ExtractionError(f"Model returned invalid JSON: {text[:200]!r}") from e
    return Extraction.from_dict(data)


def is_confident_move(extraction: Extraction, config: dict) -> bool:
    """Keep only real moves with a named person at or above `llm.min_confidence`."""
    min_conf = float(llm_settings(config)["min_confidence"])
    return extraction.is_move and bool(extraction.person) and extraction.confidence >= min_conf

