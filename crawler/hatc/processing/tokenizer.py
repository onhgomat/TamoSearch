
import re
import unicodedata


class Tokenizer:
    """
    Converts raw webpage text into normalized searchable tokens.

    Responsibilities:
    - Normalize Unicode text.
    - Convert text to lowercase.
    - Extract words and numbers.
    - Remove empty tokens.
    """

    def __init__(
        self,
        min_token_length: int = 1,
        max_token_length: int = 100,
    ):
        if (
            isinstance(min_token_length, bool)
            or not isinstance(min_token_length, int)
            or min_token_length < 1
        ):
            raise ValueError(
                "min_token_length must be a positive integer"
            )

        if (
            isinstance(max_token_length, bool)
            or not isinstance(max_token_length, int)
            or max_token_length < min_token_length
        ):
            raise ValueError(
                "max_token_length must be an integer "
                "greater than or equal to min_token_length"
            )

        self.min_token_length = min_token_length
        self.max_token_length = max_token_length

        self._token_pattern = re.compile(
            r"[^\W_]+(?:['’][^\W_]+)*",
            flags=re.UNICODE,
        )

    def normalize(self, text: str) -> str:
        """Normalize Unicode text and convert it to lowercase."""

        if not isinstance(text, str):
            raise TypeError("text must be a string")

        normalized = unicodedata.normalize("NFKC", text)

        return normalized.casefold()

    def tokenize(self, text: str) -> list[str]:
        """Convert text into normalized searchable tokens."""

        normalized = self.normalize(text)

        raw_tokens = self._token_pattern.findall(normalized)

        return [
            token
            for token in raw_tokens
            if self.min_token_length
            <= len(token)
            <= self.max_token_length
        ]

    def tokenize_unique(self, text: str) -> list[str]:
        """Return unique tokens while preserving their order."""

        return list(dict.fromkeys(self.tokenize(text)))
