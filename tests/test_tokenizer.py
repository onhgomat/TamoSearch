
import pytest

from crawler.hatc.processing.tokenizer import Tokenizer


def test_tokenizer_converts_text_to_lowercase():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize("Hello WORLD") == [
        "hello",
        "world",
    ]


def test_tokenizer_removes_punctuation():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize(
        "Hello, World! Python is awesome."
    ) == [
        "hello",
        "world",
        "python",
        "is",
        "awesome",
    ]


def test_tokenizer_preserves_numbers():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize(
        "Python 3.11 has 100 features"
    ) == [
        "python",
        "3",
        "11",
        "has",
        "100",
        "features",
    ]


def test_tokenizer_normalizes_unicode():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize("CAFÉ") == ["café"]


def test_tokenizer_handles_apostrophes():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize(
        "don't stop"
    ) == [
        "don't",
        "stop",
    ]


def test_tokenizer_removes_underscores():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize(
        "search_engine crawler_system"
    ) == [
        "search",
        "engine",
        "crawler",
        "system",
    ]


def test_tokenizer_respects_minimum_length():
    tokenizer = Tokenizer(min_token_length=3)

    assert tokenizer.tokenize(
        "I am building a search engine"
    ) == [
        "building",
        "search",
        "engine",
    ]


def test_tokenizer_respects_maximum_length():
    tokenizer = Tokenizer(max_token_length=6)

    assert tokenizer.tokenize(
        "small medium extraordinarily"
    ) == [
        "small",
        "medium",
    ]


def test_tokenizer_returns_empty_list_for_empty_text():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize("") == []


def test_tokenizer_rejects_non_string_input():
    tokenizer = Tokenizer()

    with pytest.raises(TypeError):
        tokenizer.tokenize(123)


def test_tokenizer_rejects_invalid_minimum_length():
    with pytest.raises(ValueError):
        Tokenizer(min_token_length=0)


def test_tokenizer_rejects_invalid_maximum_length():
    with pytest.raises(ValueError):
        Tokenizer(
            min_token_length=5,
            max_token_length=2,
        )


def test_tokenizer_rejects_boolean_lengths():
    with pytest.raises(ValueError):
        Tokenizer(min_token_length=True)

    with pytest.raises(ValueError):
        Tokenizer(max_token_length=True)


def test_tokenize_unique_preserves_order():
    tokenizer = Tokenizer()

    assert tokenizer.tokenize_unique(
        "Python search Python engine search"
    ) == [
        "python",
        "search",
        "engine",
    ]


def test_normalize_rejects_non_string_input():
    tokenizer = Tokenizer()

    with pytest.raises(TypeError):
        tokenizer.normalize(None)
