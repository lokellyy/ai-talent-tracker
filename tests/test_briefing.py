import shutil
from datetime import date

from conftest import REPO_NOTES, make_extraction
from tracker.briefing import build_briefing, load_moves, read_move, summarize, week_start
from tracker.notes import create_move_note

TODAY = date(2026, 12, 2)  # a Wednesday


def add(notes, config, url, signal="high", **fields):
    e = make_extraction(**fields)
    return create_move_note({"title": url, "url": url}, signal, notes, extraction=e, config=config)


def test_week_start_is_monday():
    assert week_start(date(2026, 12, 2)) == date(2026, 11, 30)
    assert week_start(date(2026, 11, 30)) == date(2026, 11, 30)


def test_summary_counts(notes, config):
    add(notes, config, "u1", date="2026-11-19")  # OpenAI -> Anthropic
    add(notes, config, "u2", date="2026-11-25", person="Bo Li", from_company="Google DeepMind",
        to_company="Anthropic")
    add(notes, config, "u3", "medium", date="2026-12-01", person="Sam Roe", from_company="OpenAI",
        to_company="Acme AI", move_type="founded", new_title="CEO")
    add(notes, config, "old", date="2025-01-01", person="Old Timer")  # outside the window

    moves = load_moves(notes)
    s = summarize(moves, date(2026, 11, 9), TODAY)

    assert len(s["window"]) == 3
    assert s["flow"]["Company - Anthropic"]["gained"] == 2
    assert s["flow"]["Company - OpenAI"]["lost"] == 2
    assert s["flow"]["Company - Google DeepMind"]["lost"] == 1
    assert [m.to_company for m in s["founded"]] == ["Company - Acme AI"]
    weeks = {w.isoformat(): (c["moves"], c["high"]) for w, c in s["weeks"].items()}
    assert weeks == {
        "2026-11-09": (0, 0),
        "2026-11-16": (1, 1),
        "2026-11-23": (1, 1),
        "2026-11-30": (1, 0),
    }


def test_briefing_note(notes, config):
    add(notes, config, "u1", date="2026-11-19")
    add(notes, config, "u3", "medium", date="2026-12-01", person="Sam Roe", from_company="OpenAI",
        to_company="Acme AI", move_type="founded", new_title="CEO")

    path = build_briefing(notes, today=TODAY, weeks=4)
    text = path.read_text(encoding="utf-8")

    assert path.name == "Briefing - 2026-12-02.md"
    assert "period_start: 2026-11-09" in text
    assert "| [[Company - Anthropic]] | 1 | 0 | +1 |" in text
    assert "| [[Company - OpenAI]] | 0 | 2 | -2 |" in text
    assert "[[Company - Acme AI]], founded by [[Person - Sam Roe]] (ex-[[Company - OpenAI]])" in text
    assert "| 2026-11-16 | 1 | 1 |" in text
    assert "Biggest net loss: [[Company - OpenAI]]" in text
    assert "—" not in text  # no em dashes


def test_empty_vault(notes):
    text = build_briefing(notes, today=TODAY).read_text(encoding="utf-8")
    assert "0 moves tracked" in text
    assert "_No moves with known companies in this period._" in text


def test_reads_sample_notes(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(REPO_NOTES, vault)
    moves = {m.stem: m for m in load_moves(vault)}

    ilya = moves["Move - 2024-05 - Ilya Sutskever Leaves OpenAI to Found SSI"]
    assert ilya.date == date(2024, 5, 14)
    assert ilya.person == "Person - Ilya Sutskever"
    assert ilya.move_type == "founded"  # inferred from the Co-Founder title

    s = summarize(list(moves.values()), date(2024, 1, 1), date(2024, 12, 31))
    assert s["flow"]["Company - OpenAI"]["lost"] == 3
    assert len(s["founded"]) == 2


def test_note_without_date_is_skipped(tmp_path):
    note = tmp_path / "Move - x.md"
    note.write_text("---\ntype: move\ndate: Opinion15\n---\n# x\n", encoding="utf-8")
    assert read_move(note) is None
    note.write_text("no frontmatter at all", encoding="utf-8")
    assert read_move(note) is None


def test_briefing_since(notes, config):
    add(notes, config, "u1", date="2026-11-19")
    add(notes, config, "old", date="2025-01-06", person="Old Timer")
    text = build_briefing(notes, today=TODAY, since=date(2025, 1, 1)).read_text(encoding="utf-8")
    assert "period_start: 2025-01-01" in text
    assert "2 moves tracked" in text
