"""News search via DuckDuckGo."""

from __future__ import annotations

from typing import Callable, Iterable

SearchFn = Callable[[str, int], Iterable[dict]]


def _default_backend() -> tuple[SearchFn, SearchFn]:
    """Return (news, text) search functions from whichever DDG package is installed."""
    try:
        from ddgs import DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS
        except ImportError as e:
            raise RuntimeError("Missing dependency. Run: pip install -r requirements.txt") from e
    ddgs = DDGS()
    return (
        lambda q, n: ddgs.news(q, max_results=n),
        lambda q, n: ddgs.text(q, max_results=n),
    )


def search_articles(
    queries: list[str],
    max_results: int = 20,
    news_fn: SearchFn | None = None,
    text_fn: SearchFn | None = None,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Run every query and return unique articles, each with a `url` key.

    News search runs first; if it returns nothing, web text search is the fallback.
    Pass `news_fn` / `text_fn` to swap the backend (used by tests).
    """
    if news_fn is None or text_fn is None:
        default_news, default_text = _default_backend()
        news_fn = news_fn or default_news
        text_fn = text_fn or default_text

    seen: set[str] = set()
    articles: list[dict] = []

    for query in queries:
        results: list[dict] = []
        try:
            results = list(news_fn(query, max_results))
        except Exception:
            pass

        if not results:
            try:
                results = list(text_fn(query, max_results))
            except Exception as e:
                log(f'  ✗  "{query}"  →  {e}')
                continue

        fresh = []
        for r in results:
            r = dict(r)
            if "url" not in r and "href" in r:
                r["url"] = r["href"]
            url = r.get("url", "")
            if url in seen:
                continue
            seen.add(url)
            fresh.append(r)

        articles.extend(fresh)
        log(f'  ✓  "{query}"  →  {len(fresh)} results')

    return articles
