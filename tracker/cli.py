"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .briefing import build_briefing
from .config import load_config, notes_dir
from .export import export_csv
from .extract import ExtractionError, extract_move, is_confident_move, llm_settings, make_client
from .filter import article_text, is_talent_move, score_move, score_signal
from .notes import SIGNAL_EMOJI, SeenUrls, create_move_note, parse_date
from .search import search_articles

MAX_LLM_ERRORS_IN_A_ROW = 3


def run_search(config: dict, use_llm: bool = True, client=None, since: date | None = None) -> int:
    queries = config.get("search", {}).get("queries", [])
    if not queries:
        print("❌  No queries found in config.yaml → search.queries")
        return 1

    notes = notes_dir(config)
    notes.mkdir(parents=True, exist_ok=True)

    if use_llm and client is None:
        try:
            client = make_client()
        except Exception as e:
            print(f"\n❌  Could not start the Claude client: {e}")
            print("    Set ANTHROPIC_API_KEY (see .env.example) or run with --no-llm.\n")
            return 1

    mode = f"LLM extraction ({llm_settings(config)['model']})" if use_llm else "keyword rules only"
    print(f"\n🔍  Searching for AI talent news...  [{mode}]\n")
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

    if since:
        before = len(articles)
        # Articles with no usable date are kept; parse_date falls back to today for them.
        articles = [a for a in articles if parse_date(a.get("date") or a.get("published")) >= since]
        print(f"📅  {before - len(articles)} articles older than {since.isoformat()} skipped\n")

    seen = SeenUrls(notes)
    rejected_urls = SeenUrls(notes, "rejected_urls.txt", rebuild=False)
    created = duplicate = rejected = 0
    errors_in_a_row = 0

    for article in articles:
        url = article.get("url", "")
        text = article_text(article)
        # Cheap keyword pass first so obvious non-moves never cost an API call.
        if not is_talent_move(text, config):
            continue
        if url in seen or (use_llm and url in rejected_urls):
            duplicate += 1
            continue

        extraction = None
        if use_llm:
            try:
                extraction = extract_move(article, config, client)
                errors_in_a_row = 0
            except ExtractionError as e:
                errors_in_a_row += 1
                print(f"  ⚠️  LLM error, skipped: {e}")
                if errors_in_a_row >= MAX_LLM_ERRORS_IN_A_ROW:
                    print("\n❌  Too many LLM errors in a row. Check your API key, or run with --no-llm.\n")
                    return 1
                continue
            if not is_confident_move(extraction, config):
                rejected += 1
                rejected_urls.add(url)
                continue

        signal = score_move(extraction, config) if extraction else score_signal(text, config)
        try:
            path = create_move_note(article, signal, notes, seen, extraction=extraction, config=config)
            if path:
                print(f"  {SIGNAL_EMOJI.get(signal, '⚪')}  {path.stem[7:][:72]}")
                created += 1
            else:
                duplicate += 1
        except OSError as e:
            print(f"  ⚠️  Skipped (error): {e}")

    print(f"\n✅  Done!  {created} new notes added to your vault.")
    print(f"    ({duplicate} already seen", end="")
    print(f", {rejected} rejected by the LLM)" if use_llm else ")")
    print("\n👉  Open Obsidian → switch to Graph View to see your talent map.\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracker",
        description="AI Talent Tracker: who's moving where in AI",
    )
    parser.add_argument("--briefing", action="store_true",
                        help="write a briefing note covering the last few weeks (see briefing.weeks)")
    parser.add_argument("--no-llm", action="store_true",
                        help="skip Claude and use keyword rules only (no API key needed)")
    parser.add_argument("--since", type=_iso_date, metavar="YYYY-MM-DD",
                        help="only keep articles from this date on; with --briefing or --csv, "
                             "only include moves from this date on")
    parser.add_argument("--csv", nargs="?", const="moves.csv", metavar="PATH",
                        help="export all Move notes to a CSV file (default: moves.csv)")
    parser.add_argument("--config", help="path to a config file (default: config.yaml)")
    return parser


def _iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date in YYYY-MM-DD form: {value!r}") from None


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config)
    notes = notes_dir(config)

    if args.briefing or args.csv:
        if args.briefing:
            weeks = int((config.get("briefing") or {}).get("weeks", 4))
            path = build_briefing(notes, weeks=weeks, since=args.since)
            print(f"\n✅  Briefing saved:  {path}\n")
        if args.csv:
            out = Path(args.csv)
            count = export_csv(notes, out, since=args.since)
            print(f"\n✅  {count} moves exported to {out}\n")
        return 0

    use_llm = not args.no_llm and (config.get("llm") or {}).get("enabled", True)
    return run_search(config, use_llm=use_llm, since=args.since)


if __name__ == "__main__":
    sys.exit(main())
