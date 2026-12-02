"""Command line entry point."""

from __future__ import annotations

import argparse
import sys

from .briefing import build_briefing
from .config import load_config, notes_dir
from .filter import article_text, is_talent_move, score_signal
from .notes import SIGNAL_EMOJI, SeenUrls, create_move_note
from .search import search_articles


def run_search(config: dict) -> int:
    queries = config.get("search", {}).get("queries", [])
    if not queries:
        print("❌  No queries found in config.yaml → search.queries")
        return 1

    notes = notes_dir(config)
    print("\n🔍  Searching for AI talent news...\n")
    try:
        articles = search_articles(queries)
    except RuntimeError as e:
        print(f"\n❌  {e}\n")
        return 1

    print(f"\n📰  {len(articles)} articles found in total\n")
    if not articles:
        print("⚠️   No articles returned from search.")
        print("    Try running again. DuckDuckGo occasionally rate-limits requests.\n")
        return 0

    seen = SeenUrls(notes)
    created = duplicate = 0
    for article in articles:
        text = article_text(article)
        if not is_talent_move(text, config):
            continue
        signal = score_signal(text, config)
        try:
            if create_move_note(article, signal, notes, seen):
                print(f"  {SIGNAL_EMOJI.get(signal, '⚪')}  {article.get('title', '')[:72]}")
                created += 1
            else:
                duplicate += 1
        except Exception as e:
            print(f"  ⚠️  Skipped (error): {e}")

    print(f"\n✅  Done!  {created} new notes added to your vault.")
    print(f"    ({duplicate} skipped as duplicates)")
    print("\n👉  Open Obsidian → switch to Graph View to see your talent map.\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracker",
        description="AI Talent Tracker: who's moving where in AI",
    )
    parser.add_argument("--briefing", action="store_true",
                        help="write a weekly briefing note from all tracked moves")
    parser.add_argument("--config", help="path to a config file (default: config.yaml)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    notes = notes_dir(config)
    (notes / "Briefings").mkdir(parents=True, exist_ok=True)

    if args.briefing:
        path = build_briefing(notes)
        print(f"\n✅  Briefing saved:  {path.relative_to(notes.parent)}\n")
        return 0
    return run_search(config)


if __name__ == "__main__":
    sys.exit(main())
