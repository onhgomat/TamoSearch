
from collections.abc import Iterable
from dataclasses import dataclass

from crawler.hatc.algorithms.eaar.controller import (
    AdaptiveRetrievalController,
    RetrievalDecision,
)
from crawler.hatc.algorithms.eaar.coverage import (
    CoverageReport,
    EvidenceCoverageAnalyzer,
)
from crawler.hatc.algorithms.eaar.decomposer import (
    DecomposedQuery,
    QueryAspectDecomposer,
)


@dataclass(frozen=True, slots=True)
class EAARResult:
    """Complete result produced by one EAAR assessment."""

    decomposed_query: DecomposedQuery
    coverage_report: CoverageReport
    retrieval_decision: RetrievalDecision
    document_count: int


class EAARPipeline:
    """
    Coordinates query decomposition, evidence analysis,
    and adaptive retrieval decisions.

    This class assesses already-retrieved documents.
    It does not perform network retrieval itself.
    """

    def __init__(
        self,
        decomposer: QueryAspectDecomposer | None = None,
        analyzer: EvidenceCoverageAnalyzer | None = None,
        controller: AdaptiveRetrievalController | None = None,
    ):
        self.decomposer = decomposer or QueryAspectDecomposer()
        self.analyzer = analyzer or EvidenceCoverageAnalyzer()
        self.controller = controller or AdaptiveRetrievalController()

    def evaluate(
        self,
        query: str,
        documents: Iterable[str],
        current_round: int = 0,
    ) -> EAARResult:
        """Evaluate retrieved documents against the original query."""

        if isinstance(documents, (str, bytes)):
            raise TypeError(
                "documents must be an iterable of strings, not one string"
            )

        document_list = list(documents)

        if not all(isinstance(document, str) for document in document_list):
            raise TypeError("every document must be a string")

        decomposed_query = self.decomposer.decompose(query)

        coverage_report = self.analyzer.analyze(
            decomposed_query.aspects,
            document_list,
        )

        retrieval_decision = self.controller.decide(
            coverage_report,
            current_round=current_round,
        )

        return EAARResult(
            decomposed_query=decomposed_query,
            coverage_report=coverage_report,
            retrieval_decision=retrieval_decision,
            document_count=len(document_list),
        )
