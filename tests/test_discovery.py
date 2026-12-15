
from crawler.hatc.core.discovery import URLDiscovery
from crawler.hatc.core.frontier import URLFrontier
from crawler.hatc.core.graph import WebGraph


def setup_discovery(max_depth=10):
    frontier = URLFrontier()
    graph = WebGraph()

    discovery = URLDiscovery(
        frontier=frontier,
        graph=graph,
        max_depth=max_depth,
    )

    return discovery, frontier, graph


def test_register_seed():
    discovery, frontier, graph = setup_discovery()

    assert discovery.register_seed("https://example.com")

    assert graph.has_node("https://example.com/")
    assert frontier.contains("https://example.com/")


def test_discover_relative_links():
    discovery, frontier, graph = setup_discovery()

    discovery.register_seed("https://example.com")

    stats = discovery.discover_links(
        "https://example.com",
        [
            ("/technology", "Technology"),
            ("/research", "Research"),
        ],
    )

    assert stats["new_nodes"] == 2
    assert stats["new_edges"] == 2
    assert stats["queued"] == 2

    assert graph.has_node("https://example.com/technology")


def test_duplicate_discovery_preserves_graph():
    discovery, frontier, graph = setup_discovery()

    discovery.register_seed("https://example.com")

    discovery.discover_links(
        "https://example.com",
        [("/research", "Research")],
    )

    stats = discovery.discover_links(
        "https://example.com",
        [("/research", "Research again")],
    )

    assert stats["new_nodes"] == 0
    assert stats["new_edges"] == 0
    assert stats["queued"] == 0


def test_discovery_depth():
    discovery, frontier, graph = setup_discovery()

    discovery.register_seed("https://example.com")

    discovery.discover_links(
        "https://example.com",
        [("/page1", "Page 1")],
    )

    node = graph.get_node("https://example.com/page1")

    assert node.candidate.depth == 1


def test_max_depth():
    discovery, frontier, graph = setup_discovery(max_depth=1)

    discovery.register_seed("https://example.com")

    discovery.discover_links(
        "https://example.com",
        [("/page1", "Page 1")],
    )

    stats = discovery.discover_links(
        "https://example.com/page1",
        [("/page2", "Page 2")],
    )

    assert stats["examined"] == 0
    assert not graph.has_node("https://example.com/page2")


def test_graph_preserves_cross_links():
    discovery, frontier, graph = setup_discovery()

    discovery.register_seed("https://example.com")

    discovery.discover_links(
        "https://example.com",
        [
            ("/a", "A"),
            ("/b", "B"),
        ],
    )

    discovery.discover_links(
        "https://example.com/a",
        [("/b", "B again")],
    )

    parents = graph.get_parents("https://example.com/b")

    assert len(parents) == 2


def test_invalid_link_rejected():
    discovery, frontier, graph = setup_discovery()

    discovery.register_seed("https://example.com")

    stats = discovery.discover_links(
        "https://example.com",
        [
            ("javascript:alert(1)", "Bad link"),
        ],
    )

    assert stats["rejected"] == 1
