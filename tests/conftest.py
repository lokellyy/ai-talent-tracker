"""Shared fixtures. Nothing here touches the network or the real Notes/ folder."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from tracker.config import DEFAULT_CONFIG, load_config
from tracker.extract import Extraction

REPO_NOTES = Path(__file__).resolve().parent.parent / "Notes"


@pytest.fixture
def config(tmp_path) -> dict:
    """The real config.yaml, pointed at a temp notes folder."""
    cfg = load_config(DEFAULT_CONFIG)
    cfg["paths"] = {"notes": str(tmp_path / "Notes")}
    return cfg


@pytest.fixture
def notes(config) -> Path:
    path = Path(config["paths"]["notes"])
    path.mkdir(parents=True)
    return path


def make_extraction(**overrides) -> Extraction:
    data = dict(
        is_move=True,
        person="Jane Doe",
        from_company="OpenAI",
        to_company="Anthropic",
        new_title="Head of Research",
        move_type="joined",
        date="2026-11-19",
        confidence=0.9,
    )
    data.update(overrides)
    return Extraction(**data)


@pytest.fixture
def extraction() -> Extraction:
    return make_extraction()


def text_response(payload, stop_reason="end_turn"):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])


class FakeClient:
    """Stands in for anthropic.Anthropic. `responder(kwargs)` returns a response or raises."""

    def __init__(self, responder):
        self.calls: list[dict] = []
        self._responder = responder
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._responder(kwargs)


@pytest.fixture
def fake_client_factory():
    return FakeClient


ARTICLES = [
    {
        "title": "Jane Doe leaves OpenAI to join Anthropic as Head of Research",
        "body": "AI researcher Jane Doe joined Anthropic this week.",
        "url": "https://example.com/jane",
        "date": "2026-11-20T10:00:00+00:00",
    },
    {
        "title": "AI companies are competing for talent with huge offers",
        "body": "Labs hired hundreds of engineers this year.",
        "url": "https://example.com/trend",
        "date": "2026-11-21",
    },
    {
        "title": "Sam Roe founded Acme AI after leaving Google DeepMind",
        "body": "",
        "url": "https://example.com/sam",
        "date": "2026-11-25",
    },
    {
        "title": "Local bakery wins award",
        "body": "Nothing to do with tech.",
        "url": "https://example.com/bakery",
        "date": "2026-11-25",
    },
]

ANSWERS = {
    "https://example.com/jane": dict(
        is_move=True, person="Jane Doe", from_company="OpenAI", to_company="Anthropic",
        new_title="Head of Research", move_type="joined", date="2026-11-19", confidence=0.95,
    ),
    "https://example.com/trend": dict(
        is_move=False, person=None, from_company=None, to_company=None,
        new_title=None, move_type="other", date=None, confidence=0.9,
    ),
    "https://example.com/sam": dict(
        is_move=True, person="Sam Roe", from_company="DeepMind", to_company="Acme AI",
        new_title="Co-founder & CEO", move_type="founded", date=None, confidence=0.85,
    ),
}


@pytest.fixture
def articles():
    return [dict(a) for a in ARTICLES]


@pytest.fixture
def scripted_client():
    """A fake client that answers based on the article title in the prompt."""

    def respond(kwargs):
        content = kwargs["messages"][0]["content"]
        for a in ARTICLES:
            if a["title"] in content:
                return text_response(ANSWERS[a["url"]])
        raise AssertionError(f"unexpected article: {content[:80]}")

    return FakeClient(respond)
