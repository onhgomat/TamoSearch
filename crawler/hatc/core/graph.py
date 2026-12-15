
import threading
from dataclasses import dataclass, field

from crawler.hatc.core.models import URLCandidate


@dataclass
class GraphNode:
    """Represents a webpage in the discovered web graph."""

    candidate: URLCandidate

    first_parent: str | None = None

    outgoing: set[str] = field(default_factory=set)

    incoming: set[str] = field(default_factory=set)


class WebGraph:
    """
    Directed graph representing discovered webpages and hyperlinks.

    Each URL has one node, but can have multiple incoming
    and outgoing edges.
    """

    def __init__(self):
        self._nodes: dict[str, GraphNode] = {}
        self._lock = threading.RLock()

    def add_node(self, candidate: URLCandidate) -> bool:
        """Add a webpage if it does not already exist."""

        with self._lock:
            if candidate.url in self._nodes:
                return False

            self._nodes[candidate.url] = GraphNode(
                candidate=candidate,
                first_parent=candidate.parent_url,
            )

            return True

    def add_edge(self, source: str, target: str) -> bool:
        """Add a directed hyperlink between two known nodes."""

        with self._lock:
            if source not in self._nodes:
                raise KeyError(f"Unknown source URL: {source}")

            if target not in self._nodes:
                raise KeyError(f"Unknown target URL: {target}")

            if target in self._nodes[source].outgoing:
                return False

            self._nodes[source].outgoing.add(target)
            self._nodes[target].incoming.add(source)

            return True

    def has_node(self, url: str) -> bool:
        with self._lock:
            return url in self._nodes

    def has_edge(self, source: str, target: str) -> bool:
        with self._lock:
            node = self._nodes.get(source)

            return node is not None and target in node.outgoing

    def get_node(self, url: str) -> GraphNode | None:
        with self._lock:
            return self._nodes.get(url)

    def get_children(self, url: str) -> tuple[str, ...]:
        with self._lock:
            node = self._nodes.get(url)

            if node is None:
                return ()

            return tuple(sorted(node.outgoing))

    def get_parents(self, url: str) -> tuple[str, ...]:
        with self._lock:
            node = self._nodes.get(url)

            if node is None:
                return ()

            return tuple(sorted(node.incoming))

    def get_stats(self) -> dict:
        with self._lock:
            return {
                "nodes": len(self._nodes),
                "edges": sum(
                    len(node.outgoing)
                    for node in self._nodes.values()
                ),
            }
