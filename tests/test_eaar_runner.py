
import pytest

from crawler.hatc.algorithms.eaar.controller import (
    AdaptiveRetrievalController,
)
from crawler.hatc.algorithms.eaar.pipeline import EAARPipeline
from crawler.hatc.algorithms.eaar.runner import (
    EAARRetrievalRunner,
)


def make_runner(max_rounds=3, target_coverage=0.85):
    pipeline = EAARPipeline(
        controller=AdaptiveRetrievalController(
            target_coverage=target_coverage,
            max_rounds=max_rounds,
        )
    )

    return EAARRetrievalRunner(pipeline)


def test_runner_retrieves_initial_documents():
    calls = []

    def retriever(query):
        calls.append(query)
        return ["MongoDB performance is excellent."]

    runner = make_runner()

    result = runner.run(
        "MongoDB performance",
        retriever,
    )

    assert calls == ["MongoDB performance"]
    assert result.termination_reason == "target_coverage_reached"
    assert result.rounds_completed == 0


def test_runner_performs_follow_up_retrieval():
    calls = []

    def retriever(query):
        calls.append(query)

        if query == "MongoDB performance security":
            return ["MongoDB performance is excellent."]

        if query == "security":
            return ["MongoDB security features protect data."]

        return []

    runner = make_runner()

    result = runner.run(
        "MongoDB performance security",
        retriever,
    )

    assert calls == [
        "MongoDB performance security",
        "security",
    ]
    assert result.rounds_completed == 1
    assert result.termination_reason == "target_coverage_reached"


def test_runner_combines_documents_across_rounds():
    def retriever(query):
        if query == "MongoDB performance security":
            return ["MongoDB performance is excellent."]

        if query == "security":
            return ["MongoDB security protects data."]

        return []

    runner = make_runner()

    result = runner.run(
        "MongoDB performance security",
        retriever,
    )

    assert len(result.retrieved_documents) == 2
    assert result.final_result.document_count == 2
    assert result.final_result.coverage_report.overall_coverage == 1.0


def test_runner_removes_duplicate_documents():
    def retriever(query):
        if query == "MongoDB performance security":
            return ["MongoDB performance is excellent."]

        if query == "security":
            return [
                "MongoDB performance is excellent.",
                "MongoDB security protects data.",
            ]

        return []

    runner = make_runner()

    result = runner.run(
        "MongoDB performance security",
        retriever,
    )

    assert len(result.retrieved_documents) == 2


def test_runner_stops_when_no_new_documents_are_found():
    def retriever(query):
        return ["MongoDB performance is excellent."]

    runner = make_runner()

    result = runner.run(
        "MongoDB performance security",
        retriever,
    )

    assert result.termination_reason == "no_new_documents"
    assert result.rounds_completed == 0


def test_runner_respects_maximum_rounds():
    calls = []

    def retriever(query):
        calls.append(query)

        if query == "MongoDB security":
            return ["MongoDB security information."]

        if query == "privacy":
            return ["MongoDB privacy information."]

        if query == "security":
            return ["MongoDB security information."]

        return []

    runner = make_runner(
        max_rounds=1,
        target_coverage=1.0,
    )

    result = runner.run(
        "MongoDB security privacy",
        retriever,
    )

    assert result.rounds_completed <= 1
    assert len(calls) <= 3


def test_runner_records_issued_queries():
    def retriever(query):
        if query == "MongoDB performance security":
            return ["MongoDB performance is excellent."]

        if query == "security":
            return ["MongoDB security information."]

        return []

    runner = make_runner()

    result = runner.run(
        "MongoDB performance security",
        retriever,
    )

    assert result.queries_issued == (
        "MongoDB performance security",
        "security",
    )


def test_runner_handles_empty_initial_results():
    runner = make_runner()

    result = runner.run(
        "MongoDB performance",
        lambda query: [],
    )

    assert result.retrieved_documents == ()
    assert result.termination_reason == "no_new_documents"


def test_runner_rejects_non_callable_retriever():
    runner = make_runner()

    with pytest.raises(TypeError):
        runner.run("MongoDB performance", None)


def test_runner_rejects_string_retriever_result():
    runner = make_runner()

    with pytest.raises(TypeError):
        runner.run(
            "MongoDB performance",
            lambda query: "not a document collection",
        )


def test_runner_rejects_invalid_retrieved_documents():
    runner = make_runner()

    with pytest.raises(TypeError):
        runner.run(
            "MongoDB performance",
            lambda query: ["valid document", 123],
        )


def test_runner_supports_generator_results():
    runner = make_runner()

    def retriever(query):
        return (
            document
            for document in ["MongoDB performance is excellent."]
        )

    result = runner.run(
        "MongoDB performance",
        retriever,
    )

    assert result.document_count if hasattr(result, "document_count") else (
        len(result.retrieved_documents) == 1
    )
