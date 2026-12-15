
import math
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

_TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)


def _normalize_tokens(text: str) -> frozenset[str]:
    """Convert text into a set of normalized lexical tokens."""

    normalized = unicodedata.normalize("NFKC", text).casefold()

    return frozenset(_TOKEN_PATTERN.findall(normalized))


@dataclass(frozen=True, slots=True)
class QueryAspect:
    """
    Represents one required aspect of a search query.

    Example:
        QueryAspect(
            name="database performance",
            terms=("database", "performance"),
            weight=2.0,
        )
    """

    name: str
    terms: tuple[str, ...]
    weight: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("aspect name must be a non-empty string")

        if not isinstance(self.terms, tuple) or not self.terms:
            raise ValueError("terms must be a non-empty tuple")

        if not math.isfinite(self.weight) or self.weight <= 0:
            raise ValueError("aspect weight must be finite and positive")

        normalized_terms = []

        for term in self.terms:
            if not isinstance(term, str):
                raise TypeError("every aspect term must be a string")

            tokens = _normalize_tokens(term)

            if len(tokens) != 1:
                raise ValueError(
                    "each aspect term must contain exactly one token"
                )

            normalized_terms.append(next(iter(tokens)))

        if len(set(normalized_terms)) != len(normalized_terms):
            raise ValueError("aspect terms must be unique after normalization")

        object.__setattr__(self, "terms", tuple(normalized_terms))


@dataclass(frozen=True, slots=True)
class QueryPlan:
    """A collection of weighted aspects required by a query."""

    aspects: tuple[QueryAspect, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.aspects, tuple) or not self.aspects:
            raise ValueError("a query plan must contain at least one aspect")

        if not all(isinstance(item, QueryAspect) for item in self.aspects):
            raise TypeError("every query plan item must be a QueryAspect")

        names = [aspect.name.casefold() for aspect in self.aspects]

        if len(names) != len(set(names)):
            raise ValueError("query aspect names must be unique")


@dataclass(frozen=True, slots=True)
class AspectCoverage:
    """Coverage details for one query aspect."""

    aspect_name: str
    matched_terms: tuple[str, ...]
    missing_terms: tuple[str, ...]
    supporting_document_indices: tuple[int, ...]
    coverage_score: float


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """Overall evidence coverage and deficit for a query plan."""

    aspect_results: tuple[AspectCoverage, ...]
    overall_coverage: float
    evidence_deficit: float

    @property
    def missing_aspects(self) -> tuple[str, ...]:
        """Return aspects that have not been fully covered."""

        return tuple(
            result.aspect_name
            for result in self.aspect_results
            if result.coverage_score < 1.0
        )


class EvidenceCoverageAnalyzer:
    """
    Measures lexical evidence coverage across retrieved documents.

    Coverage for an aspect is the fraction of its required terms
    found in at least one retrieved document.

    Overall coverage is the weighted average of aspect coverage.
    Evidence deficit is one minus overall coverage.

    This initial implementation is lexical, not semantic.
    """

    def analyze(
        self,
        query_plan: QueryPlan,
        documents: Iterable[str],
    ) -> CoverageReport:
        if not isinstance(query_plan, QueryPlan):
            raise TypeError("query_plan must be a QueryPlan")

        if isinstance(documents, (str, bytes)):
            raise TypeError(
                "documents must be an iterable of strings, not one string"
            )

        if not isinstance(documents, Iterable):
            raise TypeError("documents must be an iterable of strings")

        document_tokens = []

        for document in documents:
            if not isinstance(document, str):
                raise TypeError("every document must be a string")

            document_tokens.append(_normalize_tokens(document))

        aspect_results = []
        weighted_coverage = 0.0
        total_weight = 0.0

        for aspect in query_plan.aspects:
            matched_terms = []
            supporting_indices = []

            for term in aspect.terms:
                matching_indices = [
                    index
                    for index, tokens in enumerate(document_tokens)
                    if term in tokens
                ]

                if matching_indices:
                    matched_terms.append(term)

                    for index in matching_indices:
                        if index not in supporting_indices:
                            supporting_indices.append(index)

            missing_terms = tuple(
                term
                for term in aspect.terms
                if term not in matched_terms
            )

            coverage_score = len(matched_terms) / len(aspect.terms)

            aspect_results.append(
                AspectCoverage(
                    aspect_name=aspect.name,
                    matched_terms=tuple(matched_terms),
                    missing_terms=missing_terms,
                    supporting_document_indices=tuple(supporting_indices),
                    coverage_score=coverage_score,
                )
            )

            weighted_coverage += coverage_score * aspect.weight
            total_weight += aspect.weight

        overall_coverage = weighted_coverage / total_weight

        return CoverageReport(
            aspect_results=tuple(aspect_results),
            overall_coverage=overall_coverage,
            evidence_deficit=1.0 - overall_coverage,
        )
