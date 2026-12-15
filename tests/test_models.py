
import pytest

from crawler.hatc.core.models import URLCandidate


def test_valid_candidate_creation():
    candidate = URLCandidate(
        url="https://example.com",
        depth=1,
        relevance_score=0.8,
        priority_score=0.9,
    )

    assert candidate.url == "https://example.com"
    assert candidate.depth == 1
    assert candidate.relevance_score == 0.8


def test_negative_depth_rejected():
    with pytest.raises(ValueError):
        URLCandidate(
            url="https://example.com",
            depth=-1,
        )


def test_invalid_score_rejected():
    with pytest.raises(ValueError):
        URLCandidate(
            url="https://example.com",
            relevance_score=1.5,
        )


def test_empty_url_rejected():
    with pytest.raises(ValueError):
        URLCandidate(url="")


def test_candidate_is_immutable():
    candidate = URLCandidate(
        url="https://example.com"
    )

    with pytest.raises(AttributeError):
        candidate.depth = 5
