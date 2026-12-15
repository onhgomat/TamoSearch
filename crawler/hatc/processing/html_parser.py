
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag


@dataclass(frozen=True, slots=True)
class ParsedLink:
    """Represents a hyperlink extracted from a webpage."""

    href: str
    anchor_text: str


@dataclass(frozen=True, slots=True)
class ParsedPage:
    """Structured information extracted from HTML."""

    title: str
    text: str
    description: str
    canonical_url: str | None
    language: str | None
    links: tuple[ParsedLink, ...]
    headings: tuple[str, ...]


class HTMLParser:
    """
    Extract structured webpage information while filtering boilerplate.

    Existing boilerplate filtering is preserved and extended with
    content-root detection for documentation and article websites.
    """

    REMOVABLE_TAGS = {
        "script",
        "style",
        "noscript",
        "svg",
        "iframe",
        "canvas",
        "template",
        "nav",
        "footer",
        "form",
        "dialog",
        "menu",
    }

    BOILERPLATE_PATTERNS = (
        r"\b(?:site[-_ ]?)?navigation\b",
        r"\bnav(?:igation)?[-_ ]?(?:menu|bar|links?)\b",
        r"\b(?:cookie|consent)(?:[-_ ]?(?:banner|notice|popup|modal))?\b",
        r"\b(?:gdpr|privacy[-_ ]?notice)\b",
        r"\b(?:social[-_ ]?(?:links?|share))\b",
        r"\b(?:share[-_ ]?(?:buttons?|links?))\b",
        r"\b(?:related[-_ ]?(?:posts?|articles?|links?))\b",
        r"\b(?:recommended[-_ ]?(?:posts?|articles?))\b",
        r"\b(?:pagination|breadcrumbs?)\b",
        r"\b(?:sidebar|side[-_ ]?bar)\b",
        r"\b(?:advertisement|advertising|ad[-_ ]?container)\b",
        r"\b(?:newsletter[-_ ]?(?:signup|form))\b",
        r"\b(?:popup|pop[-_ ]?up|modal)\b",
        r"\b(?:site[-_ ]?(?:header|footer|menu))\b",
        r"\b(?:toolbar|utility[-_ ]?bar)\b",
    )

    # Additional known documentation-site containers.
    CONTENT_BOILERPLATE_SELECTORS = (
        ".toctree-wrapper",
        ".related",
        ".sphinxsidebar",
    )

    # Ordered from more specific article containers to broader containers.
    CONTENT_ROOT_SELECTORS = (
        "article",
        "main",
        '[role="main"]',
        ".document",
        ".body",
    )

    def __init__(
        self,
        max_text_length: int = 1_000_000,
        max_links: int = 500,
    ):
        if (
            isinstance(max_text_length, bool)
            or not isinstance(max_text_length, int)
            or max_text_length <= 0
        ):
            raise ValueError("max_text_length must be a positive integer")

        if (
            isinstance(max_links, bool)
            or not isinstance(max_links, int)
            or max_links <= 0
        ):
            raise ValueError("max_links must be a positive integer")

        self.max_text_length = max_text_length
        self.max_links = max_links

        self._boilerplate_pattern = re.compile(
            "|".join(self.BOILERPLATE_PATTERNS),
            flags=re.IGNORECASE,
        )

    @staticmethod
    def _clean_text(value: str) -> str:
        """Normalize whitespace in extracted text."""

        return " ".join(value.split())

    @staticmethod
    def _get_attribute_text(element: Tag) -> str:
        """Combine identifying HTML attributes into searchable text."""

        values = []

        for attribute in ("id", "class", "role", "aria-label"):
            value = element.get(attribute, "")

            if isinstance(value, list):
                values.extend(str(item) for item in value)
            elif value:
                values.append(str(value))

        return " ".join(values)

    def _is_boilerplate(self, element: Tag) -> bool:
        """Determine whether an element looks like common page boilerplate."""

        attributes = self._get_attribute_text(element)

        return bool(self._boilerplate_pattern.search(attributes))

    def _remove_boilerplate(self, soup: BeautifulSoup) -> None:
        """Remove non-content elements and common boilerplate containers."""

        for element in list(soup.find_all(True)):
            if element.parent is None:
                continue

            if element.name in self.REMOVABLE_TAGS:
                element.decompose()
                continue

            if self._is_boilerplate(element):
                element.decompose()
                continue

            role = element.get("role")

            if role in {"navigation", "contentinfo"}:
                element.decompose()

        # Remove known documentation-site navigation and TOC containers.
        for selector in self.CONTENT_BOILERPLATE_SELECTORS:
            for element in list(soup.select(selector)):
                if element.parent is not None:
                    element.decompose()

        # Preserve headers inside the primary article or main content.
        for header in list(soup.find_all("header")):
            if header.parent is None:
                continue

            if header.find_parent(["main", "article"]):
                continue

            header.decompose()

    def _find_content_root(
        self,
        soup: BeautifulSoup,
    ) -> BeautifulSoup | Tag:
        """
        Find the most likely main content container.

        Falls back to the complete cleaned document when no known
        content container exists.
        """

        for selector in self.CONTENT_ROOT_SELECTORS:
            candidates = soup.select(selector)

            for candidate in candidates:
                if candidate.get_text(" ", strip=True):
                    return candidate

        return soup

    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract the document title."""

        title_tag = soup.find("title")

        if title_tag:
            return self._clean_text(
                title_tag.get_text(" ", strip=True)
            )

        return ""

    def _extract_description(self, soup: BeautifulSoup) -> str:
        """Extract the meta description."""

        description_tag = soup.find(
            "meta",
            attrs={"name": re.compile(r"^description$", re.I)},
        )

        if not description_tag:
            return ""

        content = description_tag.get("content", "")

        if not isinstance(content, str):
            return ""

        return self._clean_text(content)

    def _extract_canonical_url(
        self,
        soup: BeautifulSoup,
    ) -> str | None:
        """Extract the canonical URL."""

        canonical_tag = soup.find(
            "link",
            rel=lambda value: (
                value
                and "canonical" in (
                    value if isinstance(value, list) else [value]
                )
            ),
        )

        if not canonical_tag:
            return None

        href = canonical_tag.get("href")

        return href if isinstance(href, str) else None

    @staticmethod
    def _extract_language(soup: BeautifulSoup) -> str | None:
        """Extract the document language."""

        html_tag = soup.find("html")

        if not html_tag:
            return None

        language = html_tag.get("lang")

        return language if isinstance(language, str) else None

    def _extract_headings(
        self,
        content_root: BeautifulSoup | Tag,
    ) -> tuple[str, ...]:
        """Extract headings from the selected content container."""

        headings = []

        for heading in content_root.find_all(
            ["h1", "h2", "h3", "h4", "h5", "h6"]
        ):
            text = self._clean_text(
                heading.get_text(" ", strip=True)
            )

            if text:
                headings.append(text)

        return tuple(headings)

    def _extract_text(
        self,
        content_root: BeautifulSoup | Tag,
    ) -> str:
        """Extract cleaned searchable text from the content container."""

        page_text = self._clean_text(
            content_root.get_text(" ", strip=True)
        )

        return page_text[:self.max_text_length]

    def _extract_links(
        self,
        content_root: BeautifulSoup | Tag,
    ) -> tuple[ParsedLink, ...]:
        """Extract hyperlinks from the selected content container."""

        links = []

        for anchor in content_root.find_all("a", href=True):
            if len(links) >= self.max_links:
                break

            href = anchor.get("href")

            if not isinstance(href, str):
                continue

            href = href.strip()

            if not href:
                continue

            anchor_text = self._clean_text(
                anchor.get_text(" ", strip=True)
            )

            links.append(
                ParsedLink(
                    href=href,
                    anchor_text=anchor_text[:500],
                )
            )

        return tuple(links)

    def parse(self, html: str) -> ParsedPage:
        """Parse HTML into structured webpage data."""

        if not isinstance(html, str):
            raise TypeError("HTML must be a string")

        soup = BeautifulSoup(html, "html.parser")

        # Extract metadata before removing document elements.
        title = self._extract_title(soup)
        description = self._extract_description(soup)
        canonical_url = self._extract_canonical_url(soup)
        language = self._extract_language(soup)

        # Preserve existing cleanup and add documentation-site cleanup.
        self._remove_boilerplate(soup)

        # Prefer article content instead of the entire website layout.
        content_root = self._find_content_root(soup)

        headings = self._extract_headings(content_root)
        page_text = self._extract_text(content_root)
        links = self._extract_links(content_root)

        return ParsedPage(
            title=title,
            text=page_text,
            description=description,
            canonical_url=canonical_url,
            language=language,
            links=links,
            headings=headings,
        )
