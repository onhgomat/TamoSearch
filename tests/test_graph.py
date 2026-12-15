
from crawler.hatc.core.graph import WebGraph
from crawler.hatc.core.models import URLCandidate


def candidate(url):
    return URLCandidate(url=url)


def test_add_node():
    graph = WebGraph()

    assert graph.add_node(candidate("https://example.com"))
    assert graph.has_node("https://example.com")


def test_duplicate_node():
    graph = WebGraph()

    graph.add_node(candidate("https://example.com"))

    assert not graph.add_node(candidate("https://example.com"))


def test_add_edge():
    graph = WebGraph()

    graph.add_node(candidate("https://example.com/a"))
    graph.add_node(candidate("https://example.com/b"))

    assert graph.add_edge(
        "https://example.com/a",
        "https://example.com/b",
    )

    assert graph.has_edge(
        "https://example.com/a",
        "https://example.com/b",
    )


def test_duplicate_edge():
    graph = WebGraph()

    graph.add_node(candidate("https://example.com/a"))
    graph.add_node(candidate("https://example.com/b"))

    graph.add_edge(
        "https://example.com/a",
        "https://example.com/b",
    )

    assert not graph.add_edge(
        "https://example.com/a",
        "https://example.com/b",
    )


def test_multiple_parents():
    graph = WebGraph()

    urls = ["a", "b", "c"]

    for url in urls:
        graph.add_node(candidate(f"https://example.com/{url}"))

    graph.add_edge(
        "https://example.com/a",
        "https://example.com/c",
    )

    graph.add_edge(
        "https://example.com/b",
        "https://example.com/c",
    )

    parents = graph.get_parents("https://example.com/c")

    assert len(parents) == 2


def test_unknown_node_edge():
    graph = WebGraph()

    graph.add_node(candidate("https://example.com/a"))

    try:
        graph.add_edge(
            "https://example.com/a",
            "https://example.com/missing",
        )
    except KeyError:
        pass
    else:
        raise AssertionError("Expected KeyError")


def test_graph_stats():
    graph = WebGraph()

    graph.add_node(candidate("https://example.com/a"))
    graph.add_node(candidate("https://example.com/b"))

    graph.add_edge(
        "https://example.com/a",
        "https://example.com/b",
    )

    assert graph.get_stats() == {
        "nodes": 2,
        "edges": 1,
    }
