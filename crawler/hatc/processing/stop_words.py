
import unicodedata
from collections.abc import Iterable


class StopWordFilter:
    """
    Removes common stop words from tokenized text.

    Supports:
    - Built-in English stop words.
    - Custom stop words.
    - Case-insensitive matching.
    - Preserving the original token order.
    """

    DEFAULT_STOP_WORDS = frozenset({
        "a", "about", "above", "after", "again", "against",
        "all", "am", "an", "and", "any", "are", "as", "at",
        "be", "because", "been", "before", "being", "below",
        "between", "both", "but", "by",
        "can", "could",
        "did", "do", "does", "doing", "down", "during",
        "each",
        "few", "for", "from", "further",
        "had", "has", "have", "having", "he", "her", "here",
        "hers", "herself", "him", "himself", "his", "how",
        "i", "if", "in", "into", "is", "it", "its", "itself",
        "just",
        "me", "more", "most", "my", "myself",
        "no", "nor", "not",
        "of", "off", "on", "once", "only", "or", "other",
        "our", "ours", "ourselves", "out", "over", "own",
        "same", "she", "should", "so", "some", "such",
        "than", "that", "the", "their", "theirs", "them",
        "themselves", "then", "there", "these", "they",
        "this", "those", "through", "to", "too",
        "under", "until", "up",
        "very",
        "was", "we", "were", "what", "when", "where",
        "which", "while", "who", "whom", "why", "will",
        "with",
        "you", "your", "yours", "yourself", "yourselves",
    })

    def __init__(
        self,
        stop_words: Iterable[str] | None = None,
    ):
        if stop_words is None:
            words = self.DEFAULT_STOP_WORDS
        else:
            if isinstance(stop_words, (str, bytes)):
                raise TypeError(
                    "stop_words must be an iterable of strings, "
                    "not a single string"
                )

            if not isinstance(stop_words, Iterable):
                raise TypeError(
                    "stop_words must be an iterable of strings"
                )

            words = stop_words

        normalized_words = set()

        for word in words:
            if not isinstance(word, str):
                raise TypeError("every stop word must be a string")

            normalized_word = self._normalize(word)

            if not normalized_word:
                raise ValueError("stop words cannot be empty")

            normalized_words.add(normalized_word)

        self.stop_words = frozenset(normalized_words)

    @staticmethod
    def _normalize(word: str) -> str:
        """Normalize a word for consistent matching."""

        return unicodedata.normalize(
            "NFKC",
            word,
        ).casefold()

    def is_stop_word(self, token: str) -> bool:
        """Check whether a token is a stop word."""

        if not isinstance(token, str):
            raise TypeError("token must be a string")

        return self._normalize(token) in self.stop_words

    def filter_tokens(
        self,
        tokens: Iterable[str],
    ) -> list[str]:
        """Remove stop words while preserving token order."""

        if isinstance(tokens, (str, bytes)):
            raise TypeError(
                "tokens must be an iterable of strings, "
                "not a single string"
            )

        if not isinstance(tokens, Iterable):
            raise TypeError("tokens must be an iterable of strings")

        filtered = []

        for token in tokens:
            if not isinstance(token, str):
                raise TypeError("every token must be a string")

            if not self.is_stop_word(token):
                filtered.append(token)

        return filtered
