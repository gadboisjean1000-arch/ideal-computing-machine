"""Real path generator driven by an explicit pipeline graph.

This is roadmap item #1: it replaces the random *demo* generator shipped in
:mod:`plus_core.core` with a deterministic enumeration of execution paths
over a directed graph of pipeline steps.

Model
-----
A pipeline is a :class:`PipelineGraph` of :class:`Node` steps connected by
:class:`Edge` transitions. Each node carries its own cost dimensions
(``time``, ``tokens``, ``risk``, ``complexity``) and the name of the agent
that runs it. A path from ``start`` to ``goal`` aggregates the cost of every
node (and any per-edge extra cost) along the way.

The resulting *paths* are plain dicts compatible with
:class:`plus_core.core.PlusCore`: they expose ``id``, ``time``, ``tokens``,
``risk``, ``complexity`` and a ``steps`` list whose entries carry an
``"agent"`` key — so they can be dispatched straight to your agents.

Everything here is pure and deterministic: given the same graph you always
get the same candidate set (no randomness), which keeps the whole pipeline
reproducible and testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

#: Cost dimensions aggregated along a path.
_COST_KEYS = ("time", "tokens", "risk", "complexity")


@dataclass(frozen=True)
class Node:
    """A single pipeline step.

    Parameters
    ----------
    name:
        Unique node identifier inside the graph.
    agent:
        Name of the agent that executes this step (dispatched by PlusCore).
    time, tokens, risk, complexity:
        Cost dimensions contributed by this step to any path that uses it.
    """

    name: str
    agent: str
    time: float = 0.0
    tokens: int = 0
    risk: float = 0.0
    complexity: int = 0


@dataclass(frozen=True)
class Edge:
    """A directed transition ``src -> dst`` with optional extra cost.

    Edge costs are *added* to the path total on top of the node costs, so a
    hand-off between two steps can carry its own latency/tokens/risk.
    """

    src: str
    dst: str
    time: float = 0.0
    tokens: int = 0
    risk: float = 0.0
    complexity: int = 0


class PipelineGraph:
    """A directed graph of pipeline steps with a single start and goal."""

    def __init__(self, nodes: List[Node], edges: List[Edge], start: str, goal: str):
        self.nodes: Dict[str, Node] = {n.name: n for n in nodes}
        self.start = start
        self.goal = goal
        self._adj: Dict[str, List[Edge]] = {name: [] for name in self.nodes}
        for e in edges:
            if e.src not in self.nodes or e.dst not in self.nodes:
                raise ValueError(f"edge {e.src}->{e.dst} references unknown node")
            self._adj[e.src].append(e)
        if start not in self.nodes:
            raise KeyError(f"start node {start!r} is not in the graph")
        if goal not in self.nodes:
            raise KeyError(f"goal node {goal!r} is not in the graph")

    def neighbors(self, name: str) -> List[str]:
        """Return the successor node names of ``name``."""
        return [e.dst for e in self._adj.get(name, [])]

    def enumerate_paths(
        self, max_paths: Optional[int] = None
    ) -> List[Tuple[List[Node], List[Edge]]]:
        """Enumerate simple (cycle-free) paths from ``start`` to ``goal``.

        Returns a list of ``(nodes, edges)`` tuples. When ``max_paths`` is
        set, enumeration stops after that many paths are found (breadth
        friendly enough for small pipelines).
        """
        results: List[Tuple[List[Node], List[Edge]]] = []

        def dfs(current: str, visited: set, path_nodes: List[Node], path_edges: List[Edge]) -> None:
            if max_paths is not None and len(results) >= max_paths:
                return
            if current == self.goal:
                results.append((list(path_nodes), list(path_edges)))
                return
            for e in self._adj.get(current, []):
                if e.dst in visited:
                    continue
                visited.add(e.dst)
                path_nodes.append(self.nodes[e.dst])
                path_edges.append(e)
                dfs(e.dst, visited, path_nodes, path_edges)
                path_edges.pop()
                path_nodes.pop()
                visited.discard(e.dst)

        dfs(self.start, {self.start}, [self.nodes[self.start]], [])
        return results


def path_from_nodes(nodes: List[Node], edges: List[Edge]) -> Dict[str, Any]:
    """Aggregate a sequence of nodes/edges into a PlusCore-compatible path."""
    totals = {k: 0 for k in _COST_KEYS}
    for n in nodes:
        for k in _COST_KEYS:
            totals[k] += getattr(n, k)
    for e in edges:
        for k in _COST_KEYS:
            totals[k] += getattr(e, k)
    return {
        "id": "->".join(n.name for n in nodes),
        "time": round(totals["time"], 6),
        "tokens": int(totals["tokens"]),
        "risk": round(totals["risk"], 6),
        "complexity": int(totals["complexity"]),
        "steps": [{"agent": n.agent, "node": n.name} for n in nodes],
    }


def graph_path_generator(graph: PipelineGraph, max_paths: Optional[int] = None):
    """Build a ``path_generator`` callable for :class:`PlusCore`.

    The returned callable has the signature ``f(state, num, rng)`` expected
    by ``PlusCore`` and ignores ``state``/``rng`` (enumeration is
    deterministic). It returns up to ``num`` candidate paths.
    """
    paths = [path_from_nodes(nodes, edges) for nodes, edges in graph.enumerate_paths(max_paths)]

    def generator(state: Any, num: int, rng: Any) -> List[Dict[str, Any]]:
        if num is None or num <= 0:
            return list(paths)
        return paths[:num]

    return generator


def demo_pipeline() -> PipelineGraph:
    """Return a small, illustrative 2-branch pipeline graph.

    ``start`` routes to either a ``coder`` branch or a ``searcher`` branch,
    both finishing at a shared ``responder``. Costs are chosen so the two
    branches trade off time/tokens against risk, which makes it easy to see
    how weights and laws change the selected path.
    """
    nodes = [
        Node("start", "router", time=0.0, tokens=0, risk=0.0, complexity=0),
        Node("coder", "coder", time=1.0, tokens=10, risk=0.10, complexity=2),
        Node("searcher", "searcher", time=5.0, tokens=5, risk=0.05, complexity=1),
        Node("responder", "responder", time=1.0, tokens=0, risk=0.10, complexity=1),
    ]
    edges = [
        Edge("start", "coder"),
        Edge("start", "searcher"),
        Edge("coder", "responder"),
        Edge("searcher", "responder"),
    ]
    return PipelineGraph(nodes, edges, start="start", goal="responder")

    return generator
