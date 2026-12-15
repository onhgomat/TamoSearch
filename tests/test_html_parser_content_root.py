
from crawler.hatc.processing.html_parser import HTMLParser


def test_parser_prefers_sphinx_document_body():
    html = """
    <html>
      <head><title>Python Tutorial</title></head>
      <body>
        <nav class="menu">Theme Previous topic Next topic</nav>
        <div class="related">Navigation index modules</div>
        <div class="sphinxsidebar">Sidebar navigation</div>
        <div class="document">
          <div class="body">
            <h1>The Python Tutorial</h1>
            <p>Python is a programming language.</p>
            <h2>Using Python</h2>
            <p>Python supports functions and modules.</p>
          </div>
          <div class="toctree-wrapper">
            <p>Unwanted table of contents</p>
          </div>
        </div>
      </body>
    </html>
    """

    page = HTMLParser().parse(html)

    assert page.headings == (
        "The Python Tutorial",
        "Using Python",
    )
    assert "Python is a programming language." in page.text
    assert "Python supports functions and modules." in page.text
    assert "Unwanted table of contents" not in page.text
    assert "Sidebar navigation" not in page.text
    assert "Navigation index modules" not in page.text


def test_parser_extracts_links_only_from_content_root():
    html = """
    <html>
      <body>
        <nav>
          <a href="/navigation">Navigation</a>
        </nav>
        <main>
          <h1>Python</h1>
          <p>Learn Python programming.</p>
          <a href="/tutorial">Read tutorial</a>
        </main>
      </body>
    </html>
    """

    page = HTMLParser().parse(html)

    assert len(page.links) == 1
    assert page.links[0].href == "/tutorial"
    assert page.links[0].anchor_text == "Read tutorial"


def test_parser_preserves_whole_document_fallback():
    html = """
    <html>
      <body>
        <h1>Welcome</h1>
        <p>This page has no recognized article container.</p>
      </body>
    </html>
    """

    page = HTMLParser().parse(html)

    assert "Welcome" in page.headings
    assert "This page has no recognized article container." in page.text


def test_parser_preserves_article_container():
    html = """
    <html>
      <body>
        <header>Website header</header>
        <article>
          <header>
            <h1>Article heading</h1>
          </header>
          <p>Article content remains available.</p>
        </article>
      </body>
    </html>
    """

    page = HTMLParser().parse(html)

    assert page.headings == ("Article heading",)
    assert "Article content remains available." in page.text
    assert "Website header" not in page.text
