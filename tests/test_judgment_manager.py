
import json

import pytest

from benchmark.judgment_manager import BenchmarkJudgmentManager


def create_candidate_file(tmp_path, candidates=None):
    """Create a minimal benchmark candidate JSON file."""

    if candidates is None:
        candidates = [
            {
                "rank": 1,
                "title": "Java Memory Management",
                "url": "https://example.com/java-memory",
                "description": "Java memory management documentation.",
                "preview": "Heap, stack, and garbage collection.",
                "scores": {
                    "hybrid": 0.9,
                    "bm25": 10.0,
                    "quality": 0.8,
                    "coverage": 0.7,
                    "proximity": 0.6,
                },
                "relevance_grade": None,
            }
        ]

    data = {
        "metadata": {
            "top_k": 10,
            "query_count": 1,
        },
        "categories": [
            {
                "category": "programming",
                "queries": [
                    {
                        "query": "Java memory management",
                        "candidate_count": len(candidates),
                        "candidates": candidates,
                    }
                ],
            }
        ],
    }

    path = tmp_path / "candidates.json"
    path.write_text(
        json.dumps(data, ensure_ascii=False),
        encoding="utf-8",
    )

    return path


def test_manager_creates_new_judgment_structure(tmp_path):
    candidates_path = create_candidate_file(tmp_path)
    judgments_path = tmp_path / "judgments.json"

    manager = BenchmarkJudgmentManager(
        candidates_path,
        judgments_path,
    )

    assert manager.judgments["queries"] == {}
    assert manager.judgments["metadata"]["human_verified"] is True
    assert not judgments_path.exists()


def test_manager_raises_when_candidate_file_is_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        BenchmarkJudgmentManager(
            tmp_path / "missing.json",
            tmp_path / "judgments.json",
        )


def test_manager_rejects_invalid_judgment_structure(tmp_path):
    candidates_path = create_candidate_file(tmp_path)
    judgments_path = tmp_path / "judgments.json"

    judgments_path.write_text(
        json.dumps({"metadata": {}, "queries": []}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid judgments file"):
        BenchmarkJudgmentManager(
            candidates_path,
            judgments_path,
        )


def test_review_saves_judgment_and_can_resume(tmp_path, monkeypatch):
    candidates_path = create_candidate_file(tmp_path)
    judgments_path = tmp_path / "judgments.json"

    manager = BenchmarkJudgmentManager(
        candidates_path,
        judgments_path,
    )

    monkeypatch.setattr(
        "builtins.input",
        lambda _: "2",
    )

    manager.review()

    saved_data = json.loads(
        judgments_path.read_text(encoding="utf-8")
    )

    query_key = "programming::Java memory management"
    document_url = "https://example.com/java-memory"

    assert (
        saved_data["queries"][query_key]["documents"][document_url][
            "relevance_grade"
        ]
        == 2
    )

    resumed_manager = BenchmarkJudgmentManager(
        candidates_path,
        judgments_path,
    )

    assert (
        resumed_manager.judgments["queries"][query_key]["documents"][
            document_url
        ]["relevance_grade"]
        == 2
    )


def test_review_rejects_invalid_input_and_accepts_valid_grade(
    tmp_path,
    monkeypatch,
    capsys,
):
    candidates_path = create_candidate_file(tmp_path)
    judgments_path = tmp_path / "judgments.json"

    manager = BenchmarkJudgmentManager(
        candidates_path,
        judgments_path,
    )

    inputs = iter(["4", "invalid", "3"])
    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    manager.review()

    output = capsys.readouterr().out

    assert output.count("Enter 0, 1, 2, 3, s, or q.") == 2

    saved_data = json.loads(
        judgments_path.read_text(encoding="utf-8")
    )

    query_key = "programming::Java memory management"
    document_url = "https://example.com/java-memory"

    assert (
        saved_data["queries"][query_key]["documents"][document_url][
            "relevance_grade"
        ]
        == 3
    )


def test_summary_counts_judgments_by_grade(tmp_path, monkeypatch, capsys):
    candidates_path = create_candidate_file(tmp_path)
    judgments_path = tmp_path / "judgments.json"

    manager = BenchmarkJudgmentManager(
        candidates_path,
        judgments_path,
    )

    monkeypatch.setattr(
        "builtins.input",
        lambda _: "2",
    )

    manager.review()
    manager.show_summary()

    output = capsys.readouterr().out

    assert "Queries reviewed: 1" in output
    assert "Documents judged: 1" in output
    assert "Grade 2: 1" in output
    assert "Grade 0: 0" in output
    assert "Grade 1: 0" in output
    assert "Grade 3: 0" in output


def test_manager_rejects_malformed_judgment_json(tmp_path):
    candidates_path = create_candidate_file(tmp_path)
    judgments_path = tmp_path / "judgments.json"

    judgments_path.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    with pytest.raises(json.JSONDecodeError):
        BenchmarkJudgmentManager(
            candidates_path,
            judgments_path,
        )
