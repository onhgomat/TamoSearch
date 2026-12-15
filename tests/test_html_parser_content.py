
import pytest

from crawler.hatc.processing.html_parser import HTMLParser


def test_parser_removes_navigation():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <nav>
                Home About Contact
            </nav>
            <main>
                <h1>Python Tutorial</h1>
                <p>Learn Python programming.</p>
            </main>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Python Tutorial" in result.text
    assert "Learn Python programming" in result.text
    assert "Home" not in result.text


def test_parser_removes_footer():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <main>
                <p>Important article content.</p>
            </main>
            <footer>
                Copyright 2026. All rights reserved.
            </footer>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Important article content" in result.text
    assert "Copyright" not in result.text


def test_parser_removes_cookie_banner():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <main>
                <p>Machine learning fundamentals.</p>
            </main>
            <div id="cookie-banner">
                We use cookies. Accept all cookies.
            </div>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Machine learning fundamentals" in result.text
    assert "Accept all cookies" not in result.text


def test_parser_removes_sidebar():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <main>
                <p>Understanding neural networks.</p>
            </main>
            <aside class="sidebar">
                Popular posts and advertisements.
            </aside>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Understanding neural networks" in result.text
    assert "Popular posts" not in result.text


def test_parser_preserves_article_header():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <main>
                <article>
                    <header>
                        <h1>Introduction to Python</h1>
                        <p>Chapter one</p>
                    </header>
                    <p>Python is a programming language.</p>
                </article>
            </main>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert "Introduction to Python" in result.text
    assert "Chapter one" in result.text
    assert "Python is a programming language" in result.text


def test_parser_preserves_main_content_links():
    parser = HTMLParser()

    html = """
    <html>
        <body>
            <nav>
                <a href="/home">Home</a>
            </nav>
            <main>
                <p>
                    Read the
                    <a href="/tutorial">Python tutorial</a>.
                </p>
            </main>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert len(result.links) == 1
    assert result.links[0].href == "/tutorial"
    assert result.links[0].anchor_text == "Python tutorial"


def test_parser_preserves_metadata():
    parser = HTMLParser()

    html = """
    <html lang="en">
        <head>
            <title>Python Documentation</title>
            <meta name="description" content="Python reference guide">
            <link rel="canonical" href="https://example.com/python">
        </head>
        <body>
            <main>
                <h1>Python</h1>
                <p>Python documentation content.</p>
            </main>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert result.title == "Python Documentation"
    assert result.description == "Python reference guide"
    assert result.canonical_url == "https://example.com/python"
    assert result.language == "en"


def test_parser_respects_max_text_length():
    parser = HTMLParser(max_text_length=30)

    html = """
    <html>
        <body>
            <main>
                <p>Python programming language is useful.</p>
            </main>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert len(result.text) <= 30


def test_parser_respects_max_links():
    parser = HTMLParser(max_links=2)

    html = """
    <html>
        <body>
            <main>
                <a href="/one">One</a>
                <a href="/two">Two</a>
                <a href="/three">Three</a>
            </main>
        </body>
    </html>
    """

    result = parser.parse(html)

    assert len(result.links) == 2


def test_parser_rejects_non_string_html():
    parser = HTMLParser()

    with pytest.raises(TypeError):
        parser.parse(None)


def test_parser_rejects_invalid_max_text_length():
    with pytest.raises(ValueError):
        HTMLParser(max_text_length=0)


def test_parser_rejects_invalid_max_links():
    with pytest.raises(ValueError):
        HTMLParser(max_links=0)
