from tracker.search import search_articles


def test_dedupes_and_normalizes_urls():
    news = {
        "q1": [{"title": "A", "url": "https://a"}, {"title": "B", "url": "https://b"}],
        "q2": [{"title": "A again", "url": "https://a"}],
    }
    text = {"q3": [{"title": "C", "href": "https://c"}]}

    out = search_articles(
        ["q1", "q2", "q3"],
        news_fn=lambda q, n: news.get(q, []),
        text_fn=lambda q, n: text.get(q, []),
        log=lambda msg: None,
    )
    assert [a["url"] for a in out] == ["https://a", "https://b", "https://c"]


def test_news_error_falls_back_to_text_and_text_error_is_skipped():
    def news(q, n):
        raise RuntimeError("rate limited")

    def text(q, n):
        if q == "bad":
            raise RuntimeError("also broken")
        return [{"title": q, "href": f"https://{q}"}]

    logs = []
    out = search_articles(["good", "bad"], news_fn=news, text_fn=text, log=logs.append)
    assert [a["url"] for a in out] == ["https://good"]
    assert any("also broken" in line for line in logs)


def test_max_results_is_passed():
    seen = []
    search_articles(["q"], max_results=5, news_fn=lambda q, n: seen.append(n) or [],
                    text_fn=lambda q, n: [], log=lambda m: None)
    assert seen == [5]
