import pytest

from conftest import make_extraction
from tracker.filter import is_talent_move, mentions_ai, mentions_move, score_move, score_signal


@pytest.mark.parametrize(
    "text",
    [
        "Jane Doe leaves OpenAI for Anthropic",
        "Google DeepMind researcher joins xAI as VP",
        "Startup appoints former Meta AI scientist as chief AI officer",
        "Ex-OpenAI CTO founded a new AI lab",
    ],
)
def test_real_moves_pass(config, text):
    assert is_talent_move(text, config)


@pytest.mark.parametrize(
    "text",
    [
        "OpenAI has 4 big challenges it needs to conquer in its quest for AI dominance",
        "Thai chef said he joined a new restaurant",  # "Thai"/"said" are not "AI"
        "Local bakery wins award",
        "The joint venture rejoined talks",  # "join" only as part of other words
    ],
)
def test_non_moves_fail(config, text):
    assert not is_talent_move(text, config)


def test_watchlist_company_counts_as_ai(config):
    assert mentions_ai("Researcher leaves Mistral", config)
    assert not mentions_ai("Researcher leaves Mistral", {})


def test_move_words_are_whole_words():
    assert mentions_move("She left the company")
    assert not mentions_move("the leftover budget")


def test_text_scoring(config):
    assert score_signal("Jane Doe named Chief Scientist at OpenAI", config) == "high"
    assert score_signal("Engineer joins OpenAI", config) == "medium"
    assert score_signal("Intern joins small startup", config) == "low"


@pytest.mark.parametrize(
    "fields, expected",
    [
        (dict(new_title="Head of Research"), "high"),  # title +2, OpenAI +1, Anthropic +1
        (dict(new_title="Software Engineer", from_company="Stripe"), "medium"),  # Anthropic +1
        (dict(new_title="Research Intern", from_company=None), "low"),  # -2 +1
        (dict(new_title="Senior Engineer", from_company="Acme", to_company="Beta"), "low"),
        (dict(new_title="CEO", from_company="Acme", to_company="NewCo", move_type="founded"), "medium"),
        (dict(new_title="Co-founder", from_company="Google DeepMind", to_company="NewCo",
              move_type="founded"), "high"),
        (dict(new_title=None, from_company=None, to_company=None), "low"),
    ],
)
def test_move_scoring(config, fields, expected):
    assert score_move(make_extraction(**fields), config) == expected


def test_move_scoring_ignores_headline_noise(config):
    # The old text scorer would see "OpenAI" and "Director" in a headline and score high.
    e = make_extraction(new_title="Engineer", from_company="Acme", to_company="Beta")
    assert score_move(e, config) == "low"
    assert score_signal("OpenAI Director says Engineer joins Beta from Acme", config) == "high"
