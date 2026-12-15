
import math
import re
import unicodedata

from crawler.hatc.storage.document import CrawledPage


class DocumentQualityScorer:
    """Estimate document quality using topic-independent signals."""

    DEFAULT_WEIGHTS = {
        "content_completeness": 0.30,
        "metadata_completeness": 0.25,
        "vocabulary_diversity": 0.25,
        "heading_structure": 0.20,
    }

    WORD_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)

    def __init__(
        self,
        weights: dict[str, float] | None = None,
        target_content_words: int = 300,
        target_vocabulary_ratio: float = 0.70,
    ) -> None:
        if (
            isinstance(target_content_words, bool)
            or not isinstance(target_content_words, int)
        ):
            raise TypeError("target_content_words must be an integer")

        if target_content_words < 1:
            raise ValueError("target_content_words must be positive")

        if (
            isinstance(target_vocabulary_ratio, bool)
            or not isinstance(target_vocabulary_ratio, (int, float))
        ):
            raise TypeError(
                "target_vocabulary_ratio must be numeric"
            )

        if (
            not math.isfinite(target_vocabulary_ratio)
            or not 0 < target_vocabulary_ratio <= 1
        ):
            raise ValueError(
                "target_vocabulary_ratio must be between 0 and 1"
            )

        selected_weights = (
            self.DEFAULT_WEIGHTS if weights is None else weights
        )

        if not isinstance(selected_weights, dict):
            raise TypeError("weights must be a dictionary")

        if set(selected_weights) != set(self.DEFAULT_WEIGHTS):
            raise ValueError(
                "weights must define every supported quality signal"
            )

        validated_weights = {}

        for name, weight in selected_weights.items():
            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
            ):
                raise TypeError("weights must be numeric")

            if not math.isfinite(weight) or weight < 0:
                raise ValueError(
                    "weights must be finite and non-negative"
                )

            validated_weights[name] = float(weight)

        if sum(validated_weights.values()) <= 0:
            raise ValueError("at least one weight must be positive")

        self.weights = validated_weights
        self.target_content_words = target_content_words
        self.target_vocabulary_ratio = float(
            target_vocabulary_ratio
        )

    @staticmethod
    def _normalize(text: str) -> str:
        return unicodedata.normalize("NFKC", text).casefold()

    def _words(self, text: str) -> list[str]:
        normalized = self._normalize(text)
        return self.WORD_PATTERN.findall(normalized)

    def _content_completeness(self, page: CrawledPage) -> float:
        words = self._words(page.content)

        return min(
            len(words) / self.target_content_words,
            1.0,
        )

    def _metadata_completeness(self, page: CrawledPage) -> float:
        signals = (
            bool(page.title.strip()),
            bool(page.description.strip()),
            bool(page.headings),
        )

        return sum(signals) / len(signals)

    def _vocabulary_diversity(self, page: CrawledPage) -> float:
        words = self._words(page.content)

        if not words:
            return 0.0

        diversity = len(set(words)) / len(words)

        return min(
            diversity / self.target_vocabulary_ratio,
            1.0,
        )

    def _heading_structure(self, page: CrawledPage) -> float:
        headings = [
            heading.strip()
            for heading in page.headings
            if heading.strip()
        ]

        if not headings:
            return 0.0

        unique_headings = {
            self._normalize(heading)
            for heading in headings
        }

        uniqueness = len(unique_headings) / len(headings)

        # A few distinct headings are enough to receive full credit.
        quantity = min(len(headings) / 3.0, 1.0)

        return quantity * uniqueness

    def analyze(self, page: CrawledPage) -> dict[str, float]:
        """Return individual quality signals and the combined score."""

        if not isinstance(page, CrawledPage):
            raise TypeError("page must be a CrawledPage")

        components = {
            "content_completeness": self._content_completeness(page),
            "metadata_completeness": self._metadata_completeness(page),
            "vocabulary_diversity": self._vocabulary_diversity(page),
            "heading_structure": self._heading_structure(page),
        }

        total_weight = sum(self.weights.values())

        overall = sum(
            components[name] * self.weights[name]
            for name in components
        ) / total_weight

        return {
            **components,
            "overall": overall,
        }

    def score(self, page: CrawledPage) -> float:
        """Return a normalized document quality score between 0 and 1."""

        return self.analyze(page)["overall"]
