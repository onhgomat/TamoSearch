
import pytest

from crawler.hatc.processing.stop_words import StopWordFilter


def test_removes_default_english_stop_words():
    stop_filter = StopWordFilter()

    tokens = [
        "this",
        "is",
        "a",
        "search",
        "engine",
    ]

    assert stop_filter.filter_tokens(tokens) == [
        "search",
        "engine",
    ]


def test_preserves_non_stop_words():
    stop_filter = StopWordFilter()

    tokens = ["python", "crawler", "search"]

    assert stop_filter.filter_tokens(tokens) == tokens


def test_preserves_token_order():
    stop_filter = StopWordFilter()

    tokens = [
        "search",
        "the",
        "web",
        "with",
        "python",
    ]

    assert stop_filter.filter_tokens(tokens) == [
        "search",
        "web",
        "python",
    ]


def test_custom_stop_words():
    stop_filter = StopWordFilter(
        stop_words={"python", "java"}
    )

    assert stop_filter.filter_tokens([
        "python",
        "search",
        "java",
        "engine",
    ]) == [
        "search",
        "engine",
    ]


def test_custom_stop_words_are_case_insensitive():
    stop_filter = StopWordFilter(
        stop_words={"Python", "SEARCH"}
    )

    assert stop_filter.filter_tokens([
        "python",
        "Search",
        "engine",
    ]) == ["engine"]


def test_default_matching_is_case_insensitive():
    stop_filter = StopWordFilter()

    assert stop_filter.filter_tokens([
        "THE",
        "Search",
        "ENGINE",
    ]) == [
        "Search",
        "ENGINE",
    ]


def test_is_stop_word():
    stop_filter = StopWordFilter()

    assert stop_filter.is_stop_word("the") is True
    assert stop_filter.is_stop_word("python") is False


def test_empty_token_list():
    stop_filter = StopWordFilter()

    assert stop_filter.filter_tokens([]) == []


def test_all_stop_words_are_removed():
    stop_filter = StopWordFilter()

    assert stop_filter.filter_tokens([
        "the",
        "is",
        "a",
        "an",
    ]) == []


def test_accepts_generator_input():
    stop_filter = StopWordFilter()

    tokens = (word for word in ["the", "search", "engine"])

    assert stop_filter.filter_tokens(tokens) == [
        "search",
        "engine",
    ]


def test_rejects_string_as_stop_words_argument():
    with pytest.raises(TypeError):
        StopWordFilter(stop_words="the")


def test_rejects_invalid_custom_stop_word():
    with pytest.raises(TypeError):
        StopWordFilter(stop_words=["the", 123])


def test_rejects_empty_custom_stop_word():
    with pytest.raises(ValueError):
        StopWordFilter(stop_words=[""])


def test_rejects_string_as_tokens_argument():
    stop_filter = StopWordFilter()

    with pytest.raises(TypeError):
        stop_filter.filter_tokens("the search engine")


def test_rejects_invalid_token():
    stop_filter = StopWordFilter()

    with pytest.raises(TypeError):
        stop_filter.filter_tokens(["search", 123])


def test_rejects_invalid_is_stop_word_input():
    stop_filter = StopWordFilter()

    with pytest.raises(TypeError):
        stop_filter.is_stop_word(123)
