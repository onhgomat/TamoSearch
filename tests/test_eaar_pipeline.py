
import pytest

from crawler.hatc.algorithms.eaar.pipeline import EAARPipeline


@pytest.fixture
def pipeline():
    return EAARPipeline()


def test_pipeline_decomposes_query(pipeline):
    result = pipeline.evaluate(
        "Compare MongoDB and MySQL performance",
        ["MongoDB performance is fast."],
    )

    assert result.decomposed_query.intent == "comparison"
    assert "mongodb" in result.decomposed_query.entities
    assert "mysql" in result.decomposed_query.entities


def test_pipeline_counts_documents(pipeline):
    documents = [
        "MongoDB performance is good.",
        "MySQL performance is also good.",
    ]

    result = pipeline.evaluate(
        "Compare MongoDB and MySQL performance",
        documents,
    )

    assert result.document_count == 2


def test_pipeline_calculates_coverage(pipeline):
    result = pipeline.evaluate(
        "MongoDB performance security",
        [
            "MongoDB performance is excellent.",
            "MongoDB security is important.",
        ],
    )

    assert result.coverage_report.overall_coverage == 1.0
    assert result.coverage_report.evidence_deficit == 0.0


def test_pipeline_detects_missing_evidence(pipeline):
    result = pipeline.evaluate(
        "MongoDB performance security",
        ["MongoDB performance is excellent."],
    )

    assert result.coverage_report.overall_coverage < 1.0
    assert result.retrieval_decision.should_retrieve is True
    assert "security" in result.retrieval_decision.follow_up_queries


def test_pipeline_stops_when_evidence_is_sufficient(pipeline):
    result = pipeline.evaluate(
        "MongoDB performance",
        ["MongoDB performance is excellent."],
    )

    assert result.retrieval_decision.should_retrieve is False
    assert (
        result.retrieval_decision.reason
        == "target_coverage_reached"
    )


def test_pipeline_handles_empty_documents(pipeline):
    result = pipeline.evaluate(
        "MongoDB performance",
        [],
    )

    assert result.document_count == 0
    assert result.coverage_report.overall_coverage == 0.0


def test_pipeline_accepts_generator_documents(pipeline):
    documents = (
        document
        for document in [
            "MongoDB performance is excellent."
        ]
    )

    result = pipeline.evaluate(
        "MongoDB performance",
        documents,
    )

    assert result.document_count == 1


def test_pipeline_preserves_retrieval_round(pipeline):
    result = pipeline.evaluate(
        "MongoDB security",
        ["MongoDB security is important."],
        current_round=2,
    )

    assert result.retrieval_decision.current_round == 2


def test_pipeline_rejects_string_as_document_collection(pipeline):
    with pytest.raises(TypeError):
        pipeline.evaluate(
            "MongoDB performance",
            "This is not a document collection",
        )


def test_pipeline_rejects_non_string_documents(pipeline):
    with pytest.raises(TypeError):
        pipeline.evaluate(
            "MongoDB performance",
            ["Valid document", 123],
        )


def test_pipeline_rejects_invalid_query(pipeline):
    with pytest.raises(ValueError):
        pipeline.evaluate("   ", ["Some document"])
