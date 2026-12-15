
import re
import unicodedata
from collections.abc import Iterable
from html import unescape

WORD_PATTERN = re.compile(r"[^\W_]+", flags=re.UNICODE)
WHITESPACE_PATTERN = re.compile(r"\s+")


class QueryAwareSnippetGenerator:
    """Generate relevant, query-focused snippets from arbitrary text."""

    def __init__(
        self,
        max_length: int = 300,
        context_chars: int = 100,
        min_match_length: int = 2,
    ) -> None:
        if (
            isinstance(max_length, bool)
            or not isinstance(max_length, int)
            or max_length < 50
        ):
            raise ValueError("max_length must be an integer of at least 50.")

        if (
            isinstance(context_chars, bool)
            or not isinstance(context_chars, int)
            or context_chars < 0
        ):
            raise ValueError("context_chars must be a non-negative integer.")

        if (
            isinstance(min_match_length, bool)
            or not isinstance(min_match_length, int)
            or min_match_length < 1
        ):
            raise ValueError("min_match_length must be a positive integer.")

        self.max_length = max_length
        self.context_chars = context_chars
        self.min_match_length = min_match_length

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize text for Unicode-aware comparisons."""

        return unicodedata.normalize("NFKC", text).casefold()

    def _extract_terms(self, query: str) -> list[str]:
        """Extract unique, normalized query terms."""

        normalized = self._normalize(query)
        terms = WORD_PATTERN.findall(normalized)

        return list(
            dict.fromkeys(
                term
                for term in terms
                if len(term) >= self.min_match_length
            )
        )

    @staticmethod
    def _clean_text(text: str) -> str:
        """Decode HTML entities and normalize whitespace."""

        text = unescape(text)
        text = unicodedata.normalize("NFC", text)
        text = WHITESPACE_PATTERN.sub(" ", text)

        return text.strip()

    @staticmethod
    def _word_positions(text: str) -> list[tuple[str, int, int]]:
        """Return normalized words and their original text positions."""

        positions = []

        for match in WORD_PATTERN.finditer(text):
            normalized_word = unicodedata.normalize(
                "NFKC",
                match.group(),
            ).casefold()

            positions.append(
                (
                    normalized_word,
                    match.start(),
                    match.end(),
                )
            )

        return positions

    def _find_best_position(
        self,
        text: str,
        terms: Iterable[str],
    ) -> int | None:
        """
        Find the strongest query-term cluster.

        Matches complete words rather than arbitrary substrings.
        Original text positions are retained, avoiding Unicode
        normalization offset errors.
        """

        term_set = set(terms)

        if not term_set:
            return None

        positions = self._word_positions(text)

        matching_positions = [
            (word, start)
            for word, start, _ in positions
            if word in term_set
        ]

        if not matching_positions:
            return None

        best_position = None
        best_score = (-1, -1, -1)

        for _, candidate_position in matching_positions:
            window_start = max(
                0,
                candidate_position - self.context_chars,
            )

            window_end = min(
                len(text),
                candidate_position + self.context_chars,
            )

            window_terms = {
                word
                for word, start, end in positions
                if start < window_end and end > window_start
            }

            matched_terms = window_terms & term_set

            match_count = sum(
                1
                for word, start, end in positions
                if (
                    start < window_end
                    and end > window_start
                    and word in term_set
                )
            )

            coverage = len(matched_terms)

            score = (
                coverage,
                match_count,
                -abs(
                    candidate_position
                    - (window_start + window_end) // 2
                ),
            )

            if score > best_score:
                best_score = score
                best_position = candidate_position

        return best_position

    def _extract_passage(
        self,
        text: str,
        position: int,
    ) -> str:
        """Extract a readable passage within the configured limit."""

        if len(text) <= self.max_length:
            return text

        start = max(
            0,
            position - self.context_chars,
        )

        end = min(
            len(text),
            start + self.max_length,
        )

        if end - start < self.max_length:
            start = max(0, end - self.max_length)

        # Prefer beginning at a word boundary.
        if start > 0:
            boundary = text.find(" ", start, min(start + 30, len(text)))

            if boundary != -1:
                start = boundary + 1

        # Prefer ending at a word boundary.
        if end < len(text):
            boundary = text.rfind(" ", max(start, end - 30), end)

            if boundary != -1:
                end = boundary

        prefix = "..." if start > 0 else ""
        suffix = "..." if end < len(text) else ""

        available_length = (
            self.max_length - len(prefix) - len(suffix)
        )

        passage = text[start:start + available_length].strip()

        snippet = f"{prefix}{passage}{suffix}"

        if len(snippet) > self.max_length:
            snippet = snippet[:self.max_length - 3] + "..."

        return snippet

    def generate(
        self,
        query: str,
        content: str,
        description: str = "",
    ) -> str:
        """Generate a query-focused snippet from webpage content."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("query cannot be empty.")

        if not isinstance(content, str):
            raise ValueError("content must be a string.")

        if not isinstance(description, str):
            raise ValueError("description must be a string.")

        terms = self._extract_terms(query)

        cleaned_content = self._clean_text(content)
        cleaned_description = self._clean_text(description)

        if not cleaned_content:
            return cleaned_description[:self.max_length]

        if not terms:
            fallback = cleaned_description or cleaned_content

            if len(fallback) > self.max_length:
                return fallback[:self.max_length - 3] + "..."

            return fallback

        position = self._find_best_position(
            cleaned_content,
            terms,
        )

        if position is not None:
            return self._extract_passage(
                cleaned_content,
                position,
            )

        fallback = cleaned_description or cleaned_content

        if len(fallback) > self.max_length:
            return fallback[:self.max_length - 3] + "..."

        return fallback

    def highlight(
        self,
        query: str,
        snippet: str,
    ) -> str:
        """Highlight complete query terms using terminal ANSI formatting."""

        if not isinstance(query, str) or not isinstance(snippet, str):
            raise ValueError("query and snippet must be strings.")

        terms = set(self._extract_terms(query))

        if not terms:
            return snippet

        replacements = []

        for match in WORD_PATTERN.finditer(snippet):
            normalized_word = self._normalize(match.group())

            if normalized_word in terms:
                replacements.append(
                    (
                        match.start(),
                        match.end(),
                        f"\033[1;33m{match.group()}\033[0m",
                    )
                )

        highlighted = snippet

        for start, end, replacement in reversed(replacements):
            highlighted = (
                highlighted[:start]
                + replacement
                + highlighted[end:]
            )

        return highlighted
