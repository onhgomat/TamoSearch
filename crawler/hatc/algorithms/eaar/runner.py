
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from crawler.hatc.algorithms.eaar.pipeline import (
    EAARPipeline,
    EAARResult,
)

DocumentRetriever = Callable[[str], Iterable[str]]


@dataclass(frozen=True, slots=True)
class EAARExecutionResult:
    """Result of a complete adaptive retrieval execution."""

    final_result: EAARResult
    retrieved_documents: tuple[str, ...]
    queries_issued: tuple[str, ...]
    rounds_completed: int
    termination_reason: str


class EAARRetrievalRunner:
    """
    Executes iterative evidence-aware retrieval.

    A retrieval function is injected by the caller. It receives a query
    and returns document text. This keeps EAAR independent of any
    particular search index, database, or retrieval implementation.
    """

    def __init__(self, pipeline: EAARPipeline | None = None):
        self.pipeline = pipeline or EAARPipeline()

    @staticmethod
    def _retrieve(
        query: str,
        retriever: DocumentRetriever,
    ) -> list[str]:
        results = retriever(query)

        if isinstance(results, (str, bytes)):
            raise TypeError(
                "retriever must return an iterable of document strings"
            )

        if not isinstance(results, Iterable):
            raise TypeError(
                "retriever must return an iterable of document strings"
            )

        documents = list(results)

        if not all(isinstance(document, str) for document in documents):
            raise TypeError(
                "every retrieved document must be a string"
            )

        return documents

    def run(
        self,
        query: str,
        retriever: DocumentRetriever,
    ) -> EAARExecutionResult:
        """
        Retrieve documents and adaptively fill evidence gaps.

        The original query is issued once. Each subsequent retrieval
        round issues all follow-up queries from the previous assessment.
        """

        if not callable(retriever):
            raise TypeError("retriever must be callable")

        documents = self._retrieve(query, retriever)
        queries_issued = [query]

        # Preserve insertion order while avoiding exact duplicates.
        unique_documents = list(dict.fromkeys(documents))
        known_documents = set(unique_documents)

        result = self.pipeline.evaluate(
            query,
            unique_documents,
            current_round=0,
        )

        rounds_completed = 0
        termination_reason = result.retrieval_decision.reason

        max_rounds = self.pipeline.controller.max_rounds

        while result.retrieval_decision.should_retrieve:
            follow_up_queries = (
                result.retrieval_decision.follow_up_queries
            )

            new_documents = []

            for follow_up_query in follow_up_queries:
                queries_issued.append(follow_up_query)

                retrieved = self._retrieve(
                    follow_up_query,
                    retriever,
                )

                for document in retrieved:
                    if document not in known_documents:
                        known_documents.add(document)
                        new_documents.append(document)

            if not new_documents:
                termination_reason = "no_new_documents"
                break

            unique_documents.extend(new_documents)
            rounds_completed += 1

            result = self.pipeline.evaluate(
                query,
                unique_documents,
                current_round=rounds_completed,
            )

            termination_reason = result.retrieval_decision.reason

            if rounds_completed >= max_rounds:
                break

        return EAARExecutionResult(
            final_result=result,
            retrieved_documents=tuple(unique_documents),
            queries_issued=tuple(queries_issued),
            rounds_completed=rounds_completed,
            termination_reason=termination_reason,
        )
