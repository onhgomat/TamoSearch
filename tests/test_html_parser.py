
import pytest

from crawler.hatc.processing.html_parser import HTMLParser


def test_extracts_title():
    parser = HTMLParser()

    result = parser.parse(
        "<html><head><title>TamoSearch</title></head></html>"
    )

    assert result.title == "TamoSearch"


def test_extracts_description():
    parser = HTMLParser()

    html = """
    <html>
        <head>
            <meta name="description" content="Search engine project">
        </head>
    </html>
    """

    result = parser.parse(html)

    assert result.description == "Search engine project"


def test_extracts_page_text():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <h1>Welcome</h1>
            <p>Building a search engine.</p>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Welcome" in result.text
    assert "Building a search engine." in result.text


def test_removes_script_and_style_content():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <p>Visible content</p>
            <script>secret_script()</script>
            <style>.hidden { display: none; }</style>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Visible content" in result.text
    assert "secret_script" not in result.text
    assert "display: none" not in result.text


def test_extracts_links():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <a href="/about">About Us</a>
            <a href="https://example.com/blog">Blog</a>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert len(result.links) == 2
    assert result.links[0].href == "/about"
    assert result.links[0].anchor_text == "About Us"


def test_extracts_headings():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <h1>Main Heading</h1>
            <h2>Sub Heading</h2>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert result.headings == (
        "Main Heading",
        "Sub Heading",
    )


def test_extracts_canonical_url():
    parser = HTMLParser()

    html = """
    <html>
        <head>
            <link rel="canonical" href="https://example.com/page">
        </head>
    </html>
    """

    result = parser.parse(html)

    assert result.canonical_url == "https://example.com/page"


def test_extracts_language():
    parser = HTMLParser()

    result = parser.parse(
        '<html lang="en"><body>Hello</body></html>'
    )

    assert result.language == "en"


def test_respects_text_limit():
    parser = HTMLParser(max_text_length=10)

    result = parser.parse(
        "<html><body>ABCDEFGHIJKLMNOPQRSTUVWXYZ</body></html>"
    )

    assert len(result.text) == 10


def test_respects_link_limit():
    parser = HTMLParser(max_links=2)

    html = """
    <html><body>
        <a href="/1">One</a>
        <a href="/2">Two</a>
        <a href="/3">Three</a>
    </body></html>
    """

    result = parser.parse(html)

    assert len(result.links) == 2


def test_rejects_non_string_html():
    parser = HTMLParser()

    with pytest.raises(TypeError):
        parser.parse(b"<html></html>")


def test_rejects_invalid_limits():
    with pytest.raises(ValueError):
        HTMLParser(max_links=0)

    with pytest.raises(ValueError):
        HTMLParser(max_text_length=0)

