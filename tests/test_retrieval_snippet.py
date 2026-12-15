
import pytest

from crawler.hatc.algorithms.retrieval.snippet import (
    QueryAwareSnippetGenerator,
)


@pytest.fixture
def generator():
    return QueryAwareSnippetGenerator()


def test_generates_snippet_containing_query_terms(generator):
    content = (
        "Python includes many built-in functions. "
        "Functions are reusable blocks of code. "
        "Classes support object-oriented programming."
    )

    snippet = generator.generate("python functions", content)

    assert "Python" in snippet
    assert "functions" in snippet.lower()


def test_prefers_matching_content_over_description(generator):
    content = "Python functions are useful for reusable code."

    snippet = generator.generate(
        "python functions",
        content,
        description="General programming documentation.",
    )

    assert "Python" in snippet


def test_uses_description_when_content_is_empty(generator):
    snippet = generator.generate(
        "python",
        "",
        "Python programming documentation.",
    )

    assert snippet == "Python programming documentation."


def test_falls_back_when_query_terms_are_missing(generator):
    snippet = generator.generate(
        "javascript",
        "Python is a programming language.",
        "Python documentation.",
    )

    assert snippet == "Python documentation."


def test_returns_content_when_description_is_unavailable(generator):
    snippet = generator.generate(
        "javascript",
        "Python is a programming language.",
    )

    assert snippet == "Python is a programming language."


def test_rejects_empty_query(generator):
    with pytest.raises(ValueError):
        generator.generate("", "Some content")


def test_rejects_invalid_content_type(generator):
    with pytest.raises(ValueError):
        generator.generate("python", 123)


def test_rejects_invalid_description_type(generator):
    with pytest.raises(ValueError):
        generator.generate("python", "Content", 123)


def test_enforces_maximum_snippet_length():
    generator = QueryAwareSnippetGenerator(
        max_length=50,
        context_chars=20,
    )

    content = (
        "A" * 100
        + " Python functions are useful. "
        + "B" * 200
    )

    snippet = generator.generate("python functions", content)

    assert len(snippet) <= 50


def test_highlights_query_terms(generator):
    snippet = "Python provides useful functions."

    highlighted = generator.highlight(
        "python functions",
        snippet,
    )

    assert "\033[1;33mPython\033[0m" in highlighted
    assert "\033[1;33mfunctions\033[0m" in highlighted


def test_highlight_preserves_unmatched_words(generator):
    snippet = "Python is powerful."

    highlighted = generator.highlight("python", snippet)

    assert " is powerful." in highlighted


def test_highlight_without_matching_terms(generator):
    snippet = "Python is powerful."

    highlighted = generator.highlight("javascript", snippet)

    assert highlighted == snippet


def test_rejects_invalid_max_length():
    with pytest.raises(ValueError):
        QueryAwareSnippetGenerator(max_length=10)


def test_rejects_invalid_context_chars():
    with pytest.raises(ValueError):
        QueryAwareSnippetGenerator(context_chars=-1)


def test_rejects_invalid_min_match_length():
    with pytest.raises(ValueError):
        QueryAwareSnippetGenerator(min_match_length=0)


def test_does_not_match_partial_words(generator):
    snippet = generator.generate(
        "art",
        "Articles contain useful information.",
        "No exact match available.",
    )

    assert snippet == "No exact match available."


def test_decodes_html_entities(generator):
    snippet = generator.generate(
        "science",
        "Science &amp; technology are closely connected.",
    )

    assert "&" in snippet
    assert "&amp;" not in snippet


def test_matches_unicode_words(generator):
    snippet = generator.generate(
        "café",
        "A café offers coffee and refreshments.",
    )

    assert "café" in snippet


def test_highlights_complete_words_only(generator):
    snippet = "Art and article are different."

    highlighted = generator.highlight("art", snippet)

    assert "\033[1;33mArt\033[0m" in highlighted
    assert "\033[1;33marticle\033[0m" not in highlighted


def test_snippet_length_includes_ellipsis():
    generator = QueryAwareSnippetGenerator(
        max_length=50,
        context_chars=20,
    )

    content = "A" * 100 + " target " + "B" * 100

    snippet = generator.generate("target", content)

    assert len(snippet) <= 50


def test_empty_query_terms_use_content_fallback(generator):
    snippet = generator.generate(
        "a",
        "A useful document containing information.",
    )

    assert snippet == "A useful document containing information."
