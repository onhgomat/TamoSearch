
import re
import unicodedata
from dataclasses import dataclass

from crawler.hatc.algorithms.eaar.coverage import (
    QueryAspect,
    QueryPlan,
)


@dataclass(frozen=True, slots=True)
class DecomposedQuery:
    """Structured interpretation of a search query."""

    original_query: str
    normalized_query: str
    intent: str
    entities: tuple[str, ...]
    aspects: QueryPlan


class QueryAspectDecomposer:
    """
    Deterministic rule-based query decomposer.

    Identifies query intent, known entities, attributes,
    context terms, and remaining general concepts.
    """

    INTENT_PATTERNS = {
        "instruction": (
            "how to",
            "steps to",
            "guide to",
            "tutorial",
        ),
        "comparison": (
            "compare",
            "versus",
            "vs",
            "difference",
            "differences",
        ),
        "definition": (
            "what is",
            "what are",
            "define",
            "meaning of",
        ),
        "explanation": (
            "why",
            "how",
            "explain",
        ),
    }

    ATTRIBUTE_TERMS = {
        "performance": (
            "performance",
            "speed",
            "latency",
            "throughput",
        ),
        "security": (
            "security",
            "secure",
            "privacy",
            "vulnerability",
        ),
        "cost": (
            "cost",
            "price",
            "pricing",
            "expense",
        ),
        "scalability": (
            "scalability",
            "scalable",
            "scaling",
        ),
        "reliability": (
            "reliability",
            "reliable",
            "availability",
        ),
    }

    CONTEXT_TERMS = {
        "small",
        "large",
        "enterprise",
        "beginner",
        "production",
        "application",
        "applications",
        "project",
        "projects",
        "business",
        "businesses",
        "development",
        "deployment",
    }

    STOP_TERMS = {
        "a",
        "an",
        "and",
        "are",
        "for",
        "in",
        "is",
        "of",
        "on",
        "or",
        "the",
        "to",
        "with",
    }

    def __init__(
        self,
        entity_vocabulary: tuple[str, ...] | None = None,
    ):
        if entity_vocabulary is None:
            entity_vocabulary = (
                "mongodb",
                "mysql",
                "postgresql",
                "sqlite",
                "python",
                "java",
                "javascript",
                "react",
                "django",
                "fastapi",
                "machine learning",
                "deep learning",
                "artificial intelligence",
                "search engine",
            )

        if isinstance(entity_vocabulary, (str, bytes)):
            raise TypeError(
                "entity_vocabulary must be an iterable of strings"
            )

        normalized_entities = []

        for entity in entity_vocabulary:
            if not isinstance(entity, str):
                raise TypeError("every entity must be a string")

            normalized = self._normalize(entity)

            if not normalized:
                raise ValueError(
                    "entity vocabulary cannot contain empty values"
                )

            normalized_entities.append(normalized)

        self.entity_vocabulary = tuple(
            sorted(
                set(normalized_entities),
                key=lambda item: (-len(item), item),
            )
        )

    @staticmethod
    def _normalize(text: str) -> str:
        return unicodedata.normalize(
            "NFKC",
            text,
        ).casefold().strip()

    @staticmethod
    def _contains_phrase(text: str, phrase: str) -> bool:
        pattern = rf"(?<!\w){re.escape(phrase)}(?!\w)"
        return re.search(pattern, text) is not None

    def _detect_intent(self, query: str) -> str:
        for intent, patterns in self.INTENT_PATTERNS.items():
            ordered_patterns = sorted(
                patterns,
                key=len,
                reverse=True,
            )

            if any(
                self._contains_phrase(query, pattern)
                for pattern in ordered_patterns
            ):
                return intent

        return "general"

    def _extract_entities(self, query: str) -> tuple[str, ...]:
        return tuple(
            entity
            for entity in self.entity_vocabulary
            if self._contains_phrase(query, entity)
        )

    def _extract_attributes(
        self,
        query: str,
    ) -> list[QueryAspect]:
        aspects = []

        for category, terms in self.ATTRIBUTE_TERMS.items():
            matched_terms = tuple(
                term
                for term in terms
                if self._contains_phrase(query, term)
            )

            if matched_terms:
                aspects.append(
                    QueryAspect(
                        name=category,
                        terms=matched_terms,
                        weight=2.0,
                    )
                )

        return aspects

    def _extract_context(self, query: str) -> list[QueryAspect]:
        context_terms = tuple(
            term
            for term in sorted(self.CONTEXT_TERMS)
            if self._contains_phrase(query, term)
        )

        if not context_terms:
            return []

        return [
            QueryAspect(
                name="context",
                terms=context_terms,
                weight=1.0,
            )
        ]

    def _extract_general_terms(
        self,
        query: str,
        entities: tuple[str, ...],
        aspects: list[QueryAspect],
    ) -> list[QueryAspect]:
        remaining = query

        for entity in entities:
            remaining = re.sub(
                rf"(?<!\w){re.escape(entity)}(?!\w)",
                " ",
                remaining,
            )

        for intent_patterns in self.INTENT_PATTERNS.values():
            for pattern in intent_patterns:
                # Preserve tutorial as a searchable concept.
                if pattern == "tutorial":
                    continue

                remaining = re.sub(
                    rf"(?<!\w){re.escape(pattern)}(?!\w)",
                    " ",
                    remaining,
                )

        for aspect in aspects:
            for term in aspect.terms:
                remaining = re.sub(
                    rf"(?<!\w){re.escape(term)}(?!\w)",
                    " ",
                    remaining,
                )

        tokens = re.findall(r"\w+", remaining)

        general_terms = tuple(
            token
            for token in dict.fromkeys(tokens)
            if token not in self.STOP_TERMS
        )

        if not general_terms:
            return []

        return [
            QueryAspect(
                name="general concepts",
                terms=general_terms,
                weight=1.0,
            )
        ]

    def decompose(self, query: str) -> DecomposedQuery:
        if not isinstance(query, str):
            raise TypeError("query must be a string")

        normalized = self._normalize(query)

        if not normalized:
            raise ValueError("query cannot be empty")

        entities = self._extract_entities(normalized)
        intent = self._detect_intent(normalized)

        aspects = []

        aspects.extend(self._extract_attributes(normalized))
        aspects.extend(self._extract_context(normalized))

        aspects.extend(
            self._extract_general_terms(
                normalized,
                entities,
                aspects,
            )
        )

        if not aspects:
            fallback_terms = tuple(
                dict.fromkeys(
                    re.findall(r"\w+", normalized)
                )
            )

            aspects.append(
                QueryAspect(
                    name="general concepts",
                    terms=fallback_terms,
                    weight=1.0,
                )
            )

        return DecomposedQuery(
            original_query=query,
            normalized_query=normalized,
            intent=intent,
            entities=entities,
            aspects=QueryPlan(aspects=tuple(aspects)),
        )
