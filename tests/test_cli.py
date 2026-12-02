import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from conftest import FakeClient, text_response
from tracker import cli

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def run(monkeypatch, tmp_path, config, articles):
    """Run the CLI with search and Claude mocked out. Returns (exit code, output)."""
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.setattr(cli, "search_articles", lambda queries, **kw: articles)

    def _run(*args, client=None):
        if client is not None:
            monkeypatch.setattr(cli, "make_client", lambda: client)
        return cli.main(["--config", str(config_path), *args])

    return _run


def notes_in(config):
    return sorted(p.name for p in Path(config["paths"]["notes"]).glob("*.md"))


def test_llm_mode_end_to_end(run, config, scripted_client, capsys):
    assert run(client=scripted_client) == 0
    assert notes_in(config) == [
        "Company - Acme AI.md",
        "Company - Anthropic.md",
        "Company - Google DeepMind.md",
        "Company - OpenAI.md",
        "Move - 2026-11-19 - Jane Doe - OpenAI to Anthropic.md",
        "Move - 2026-11-25 - Sam Roe - founds Acme AI (ex-Google DeepMind).md",
        "Person - Jane Doe.md",
        "Person - Sam Roe.md",
    ]
    # The bakery story never reaches the LLM; the trend story is rejected by it.
    assert len(scripted_client.calls) == 3
    assert "2 new notes" in capsys.readouterr().out

    # Second run: nothing new, and nothing is sent to the LLM again.
    assert run(client=scripted_client) == 0
    assert len(scripted_client.calls) == 3
    assert "0 new notes" in capsys.readouterr().out


def test_no_llm_mode(run, config, monkeypatch):
    def fail():
        raise AssertionError("must not create a client in --no-llm mode")

    monkeypatch.setattr(cli, "make_client", fail)
    assert run("--no-llm") == 0
    names = notes_in(config)
    assert len(names) == 3  # keyword rules keep the trend story too
    assert not any(n.startswith(("Person", "Company")) for n in names)


def test_llm_disabled_in_config(tmp_path, config, articles, monkeypatch):
    config["llm"]["enabled"] = False
    path = tmp_path / "off.yaml"
    path.write_text(yaml.safe_dump(config))
    monkeypatch.setattr(cli, "search_articles", lambda q, **kw: articles)
    monkeypatch.setattr(cli, "make_client", lambda: pytest.fail("client created"))
    assert cli.main(["--config", str(path)]) == 0


def test_stops_after_repeated_llm_errors(run, config, capsys):
    def boom(kw):
        raise ConnectionError("bad key")

    client = FakeClient(boom)
    assert run(client=client) == 1
    assert "Too many LLM errors" in capsys.readouterr().out
    assert notes_in(config) == []


def test_one_bad_response_is_skipped(run, config, articles):
    def respond(kw):
        if "Jane Doe" in kw["messages"][0]["content"]:
            return text_response("garbage")
        return text_response({"is_move": False, "person": None, "from_company": None,
                              "to_company": None, "new_title": None, "move_type": "other",
                              "date": None, "confidence": 0.9})

    assert run(client=FakeClient(respond)) == 0
    assert notes_in(config) == []


def test_briefing_flag(run, config, scripted_client):
    run(client=scripted_client)
    assert run("--briefing") == 0
    briefings = list((Path(config["paths"]["notes"]) / "Briefings").glob("Briefing - *.md"))
    assert len(briefings) == 1


def test_wrapper_script_runs():
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "tracker.py"), "--help"],
        capture_output=True, text=True, check=True,
    )
    assert "--no-llm" in out.stdout


def test_since_skips_old_articles(run, config, scripted_client, capsys):
    assert run("--since", "2026-11-24", client=scripted_client) == 0
    names = notes_in(config)
    assert "Move - 2026-11-25 - Sam Roe - founds Acme AI (ex-Google DeepMind).md" in names
    assert not any("Jane Doe" in n for n in names)
    assert "older than 2026-11-24 skipped" in capsys.readouterr().out


def test_since_rejects_bad_dates(run):
    with pytest.raises(SystemExit):
        run("--since", "last week")


def test_csv_export(run, config, scripted_client, tmp_path):
    import csv

    run(client=scripted_client)
    out = tmp_path / "out" / "moves.csv"
    assert run("--csv", str(out)) == 0
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [(r["date"], r["person"], r["from_company"], r["to_company"], r["move_type"]) for r in rows] == [
        ("2026-11-25", "Sam Roe", "Google DeepMind", "Acme AI", "founded"),
        ("2026-11-19", "Jane Doe", "OpenAI", "Anthropic", "joined"),
    ]
    assert rows[1]["source"] == "https://example.com/jane"
    assert rows[1]["new_title"] == "Head of Research"

    assert run("--csv", str(out), "--since", "2026-11-20") == 0
    assert len(list(csv.DictReader(out.open(encoding="utf-8")))) == 1
