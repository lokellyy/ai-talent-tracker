import pytest

from conftest import FakeClient, make_extraction, text_response
from tracker.extract import (
    SCHEMA,
    Extraction,
    ExtractionError,
    extract_move,
    is_confident_move,
)

ARTICLE = {"title": "Jane Doe leaves OpenAI for Anthropic", "body": "snippet", "date": "2026-11-20"}
GOOD = dict(is_move=True, person="Jane Doe", from_company="OpenAI", to_company="Anthropic",
            new_title="Head of Research", move_type="joined", date=None, confidence=0.9)


def test_request_shape(config):
    client = FakeClient(lambda kw: text_response(GOOD))
    result = extract_move(ARTICLE, config, client)

    assert result == Extraction(**GOOD)
    call = client.calls[0]
    assert call["model"] == config["llm"]["model"] == "claude-sonnet-5-5"
    assert call["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert call["output_config"]["effort"] == "low"
    assert "Jane Doe leaves OpenAI" in call["messages"][0]["content"]
    assert call["fallbacks"] == "default"


def test_model_comes_from_config(config):
    config["llm"]["model"] = "claude-haiku-5-5"
    client = FakeClient(lambda kw: text_response(GOOD))
    extract_move(ARTICLE, config, client)
    assert client.calls[0]["model"] == "claude-haiku-5-5"


def test_schema_matches_dataclass():
    assert set(SCHEMA["required"]) == set(Extraction.__dataclass_fields__)


def test_refusal_is_not_a_move(config):
    client = FakeClient(lambda kw: text_response("", stop_reason="refusal"))
    assert extract_move(ARTICLE, config, client).is_move is False


def test_invalid_json_raises(config):
    client = FakeClient(lambda kw: text_response("not json"))
    with pytest.raises(ExtractionError):
        extract_move(ARTICLE, config, client)


def test_api_error_raises(config):
    def boom(kw):
        raise ConnectionError("network down")

    with pytest.raises(ExtractionError, match="network down"):
        extract_move(ARTICLE, config, FakeClient(boom))


def test_from_dict_cleans_values():
    e = Extraction.from_dict(
        {"is_move": True, "person": "  Jane  ", "from_company": "", "move_type": "weird",
         "confidence": 7, "to_company": None}
    )
    assert e.person == "Jane"
    assert e.from_company is None
    assert e.move_type == "other"
    assert e.confidence == 1.0
    assert Extraction.from_dict({"is_move": True, "confidence": "high"}).confidence == 0.0


@pytest.mark.parametrize(
    "fields, keep",
    [
        ({}, True),
        ({"is_move": False}, False),
        ({"person": None}, False),
        ({"confidence": 0.59}, False),
        ({"confidence": 0.6}, True),
    ],
)
def test_confidence_gate(config, fields, keep):
    assert is_confident_move(make_extraction(**fields), config) is keep
