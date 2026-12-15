
import pytest

from crawler.hatc.processing.html_parser import ParsedLink
from crawler.hatc.processing.link_processor import LinkProcessor


def test_resolves_relative_urls():
    processor = LinkProcessor()

    result = processor.process(
        "https://example.com/blog/",
        [ParsedLink("/about", "About")],
    )

    assert len(result.accepted) == 1
    assert result.accepted[0].href == "https://example.com/about"


def test_resolves_absolute_urls():
    processor = LinkProcessor()

    result = processor.process(
        "https://example.com/",
        [ParsedLink("https://other.com/page", "Other")],
    )

    assert result.accepted[0].href == "https://other.com/page"


def test_rejects_unsupported_schemes():
    processor = LinkProcessor()

    result = processor.process(
        "https://example.com/",
        [
            ParsedLink("mailto:test@example.com", "Email"),
            ParsedLink("javascript:void(0)", "Script"),
            ParsedLink("tel:123456789", "Phone"),
        ],
    )

    assert len(result.accepted) == 0
    assert result.rejected == 3


def test_filters_non_html_extensions():
    processor = LinkProcessor()

    result = processor.process(
        "https://example.com/",
        [
            ParsedLink("/document.pdf", "PDF"),
            ParsedLink("/image.png", "Image"),
            ParsedLink("/article", "Article"),
        ],
    )

    assert len(result.accepted) == 1
    assert result.accepted[0].href == "https://example.com/article"


def test_removes_duplicate_urls():
    processor = LinkProcessor()

    result = processor.process(
        "https://example.com/",
        [
            ParsedLink("/about", "About"),
            ParsedLink("https://example.com/about", "About Us"),
        ],
    )

    assert len(result.accepted) == 1
    assert result.duplicates == 1


def test_restricts_allowed_domains():
    processor = LinkProcessor(
        allowed_domains={"example.com"}
    )

    result = processor.process(
        "https://example.com/",
        [
            ParsedLink("/about", "About"),
            ParsedLink("https://other.com/", "Other"),
            ParsedLink("https://blog.example.com/", "Blog"),
        ],
    )

    assert len(result.accepted) == 2
    assert result.rejected == 1


def test_rejects_excessively_long_urls():
    processor = LinkProcessor(max_url_length=50)

    result = processor.process(
        "https://example.com/",
        [ParsedLink("/" + "a" * 100, "Long URL")],
    )

    assert result.rejected == 1
    assert len(result.accepted) == 0


def test_supports_custom_blocked_extensions():
    processor = LinkProcessor(
        blocked_extensions={".csv"}
    )

    result = processor.process(
        "https://example.com/",
        [
            ParsedLink("/data.csv", "Data"),
            ParsedLink("/article", "Article"),
        ],
    )

    assert len(result.accepted) == 1


def test_rejects_invalid_configuration():
    with pytest.raises(ValueError):
        LinkProcessor(max_url_length=0)


def test_preserves_anchor_text():
    processor = LinkProcessor()

    result = processor.process(
        "https://example.com/",
        [ParsedLink("/about", "About Our Company")],
    )

    assert result.accepted[0].anchor_text == "About Our Company"
