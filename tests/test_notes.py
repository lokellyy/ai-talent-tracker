import shutil

import yaml

from conftest import REPO_NOTES, make_extraction
from tracker.notes import SeenUrls, add_move_to_entity, clean_name, create_move_note

ARTICLE = {
    "title": "Jane Doe leaves OpenAI to join Anthropic",
    "body": "Details here.",
    "url": "https://example.com/jane",
    "date": "2026-11-20",
}


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    return yaml.safe_load(text.split("---")[1])


def test_move_note_with_extraction(notes, config, extraction):
    path = create_move_note(ARTICLE, "high", notes, extraction=extraction, config=config)

    assert path.name == "Move - 2026-11-19 - Jane Doe - OpenAI to Anthropic.md"
    meta = frontmatter(path)
    assert meta["person"] == "[[Person - Jane Doe]]"
    assert meta["from_company"] == "[[Company - OpenAI]]"
    assert meta["to_company"] == "[[Company - Anthropic]]"
    assert meta["new_title"] == "Head of Research"
    assert meta["move_type"] == "joined"
    assert meta["source"] == ARTICLE["url"]
    body = path.read_text(encoding="utf-8")
    assert (
        "[[Person - Jane Doe]] moved from [[Company - OpenAI]] to [[Company - Anthropic]] "
        "as **Head of Research**." in body
    )


def test_entity_notes_are_created(notes, config, extraction):
    move = create_move_note(ARTICLE, "high", notes, extraction=extraction, config=config)
    person = (notes / "Person - Jane Doe.md").read_text(encoding="utf-8")
    lost = (notes / "Company - OpenAI.md").read_text(encoding="utf-8")
    gained = (notes / "Company - Anthropic.md").read_text(encoding="utf-8")

    assert "type: person" in person and f"[[{move.stem}]]" in person
    assert "lost [[Person - Jane Doe]]" in lost
    assert "gained [[Person - Jane Doe]] as Head of Research" in gained


def test_founding_wording(notes, config):
    e = make_extraction(person="Sam Roe", from_company="DeepMind", to_company="Acme AI",
                        new_title="CEO", move_type="founded", date=None)
    path = create_move_note({**ARTICLE, "url": "https://x/sam"}, "high", notes, extraction=e, config=config)
    # DeepMind is mapped to Google DeepMind by entity_aliases in config.yaml.
    assert path.name == "Move - 2026-11-20 - Sam Roe - founds Acme AI (ex-Google DeepMind).md"
    assert "left [[Company - Google DeepMind]] to found [[Company - Acme AI]]" in path.read_text()
    assert "founded by [[Person - Sam Roe]]" in (notes / "Company - Acme AI.md").read_text()


def test_partial_extraction(notes, config):
    e = make_extraction(from_company=None, new_title=None)
    path = create_move_note(ARTICLE, "medium", notes, extraction=e, config=config)
    assert path.name == "Move - 2026-11-19 - Jane Doe - joins Anthropic.md"
    assert "from_company" not in frontmatter(path)
    assert not list(notes.glob("Company - OpenAI.md"))


def test_keyword_mode_note(notes):
    path = create_move_note({**ARTICLE, "date": "Opinion15"}, "low", notes)
    assert path.name.startswith("Move - ")
    assert "Opinion15" not in path.name
    assert path.name.endswith(" - Jane Doe leaves OpenAI to join Anthropic.md")
    assert "Connect this move to notes in your vault" in path.read_text()
    assert not list(notes.glob("Person - *.md"))


def test_duplicate_url_is_skipped(notes, config, extraction):
    seen = SeenUrls(notes)
    assert create_move_note(ARTICLE, "high", notes, seen, extraction=extraction, config=config)
    assert create_move_note(ARTICLE, "high", notes, seen, extraction=extraction, config=config) is None
    # A fresh index loaded from disk also knows the URL.
    assert ARTICLE["url"] in SeenUrls(notes)


def test_same_name_different_url_gets_suffix(notes, config, extraction):
    a = create_move_note(ARTICLE, "high", notes, extraction=make_extraction(), config=config)
    b = create_move_note({**ARTICLE, "url": "https://other"}, "high", notes,
                         extraction=make_extraction(), config=config)
    assert a != b and b.name.endswith("(2).md")


def test_seen_index_rebuilds_from_existing_notes(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(REPO_NOTES, vault)
    seen = SeenUrls(vault)
    assert "https://techcrunch.com/2024/09/26/openai-cto-mira-murati-is-leaving/" in seen
    assert (vault / ".tracker" / "seen_urls.txt").exists()


def test_existing_notes_keep_their_text(tmp_path, config):
    vault = tmp_path / "vault"
    shutil.copytree(REPO_NOTES, vault)
    before = {p.name: p.read_text(encoding="utf-8") for p in vault.glob("*.md")}

    e = make_extraction(person="john schulman", from_company="anthropic",
                        to_company="Thinking Machines", new_title="Chief Scientist", date="2025-02")
    move = create_move_note({**ARTICLE, "url": "https://x/js"}, "high", vault, extraction=e, config=config)

    # Spelling of the existing notes wins.
    assert move.name == "Move - 2025-02-01 - John Schulman - Anthropic to Thinking Machines Lab.md"
    for name in ["Person - John Schulman.md", "Company - Anthropic.md", "Company - Thinking Machines Lab.md"]:
        after = (vault / name).read_text(encoding="utf-8")
        old_lines = before[name].rstrip("\n").splitlines()
        new_lines = after.splitlines()
        # Every original line is still there, in order; only new lines were added.
        it = iter(new_lines)
        assert all(line in it for line in old_lines), name
        assert f"[[{move.stem}]]" in after

    # John Schulman's note already has "## Career Moves"; the line goes there.
    person = (vault / "Person - John Schulman.md").read_text(encoding="utf-8")
    assert "## Moves" not in person
    # No other note changed.
    for name, text in before.items():
        if name not in {"Person - John Schulman.md", "Company - Anthropic.md",
                        "Company - Thinking Machines Lab.md"}:
            assert (vault / name).read_text(encoding="utf-8") == text


def test_add_move_inserts_into_existing_section(tmp_path):
    note = tmp_path / "Company - X.md"
    note.write_text("# X\n\n## Moves\n- old\n\n## Funding\n- seed\n", encoding="utf-8")
    add_move_to_entity(note, "company", "X", "- new [[Move - a]]")
    assert note.read_text() == "# X\n\n## Moves\n- old\n- new [[Move - a]]\n\n## Funding\n- seed\n"
    # Same move again: no change.
    add_move_to_entity(note, "company", "X", "- new [[Move - a]]")
    assert note.read_text().count("[[Move - a]]") == 1


def test_add_move_appends_section(tmp_path):
    note = tmp_path / "Company - Y.md"
    note.write_text("# Y\n\nMy notes.", encoding="utf-8")
    add_move_to_entity(note, "company", "Y", "- line")
    assert note.read_text() == "# Y\n\nMy notes.\n\n## Moves\n- line\n"


def test_clean_name():
    assert clean_name('A/B: "C" [D] #1?') == "AB C D 1"
    assert clean_name("  spaced   out  ") == "spaced out"
    long = clean_name("word " * 40)
    assert len(long) <= 80 and not long.endswith(" ")
