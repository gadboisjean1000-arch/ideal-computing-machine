"""Unit tests for the real pipeline-graph generator (plus_core.graph).

These cover roadmap item #1: deterministic enumeration of execution paths
over a directed pipeline graph, and their integration with PlusCore.
"""

import pytest

from plus_core import (
    Edge,
    Node,
    PipelineGraph,
    PlusCore,
    graph_path_generator,
)
from plus_core.graph import path_from_nodes


def sample_graph() -> PipelineGraph:
    """A small diamond pipeline: start -> {a, b} -> goal.

    With unit weights the two paths cost:
      start->a->goal  time 2, tokens 10, risk 0.20, complexity 3 -> 15.20
      start->b->goal  time 6, tokens 5,  risk 0.15, complexity 2 -> 13.15
    so 'b' is the global minimum (cheaper overall, and slightly safer),
    while 'a' is the faster/lower-complexity branch — good for showing how
    custom weights or a risk law flip the selection.
    """
    nodes = [
        Node("start", "router", time=0.0, tokens=0, risk=0.0, complexity=0),
        Node("a", "coder", time=1.0, tokens=10, risk=0.1, complexity=2),
        Node("b", "searcher", time=5.0, tokens=5, risk=0.05, complexity=1),
        Node("goal", "responder", time=1.0, tokens=0, risk=0.1, complexity=1),
    ]
    edges = [
        Edge("start", "a"),
        Edge("start", "b"),
        Edge("a", "goal"),
        Edge("b", "goal"),
    ]
    return PipelineGraph(nodes, edges, start="start", goal="goal")


# --------------------------------------------------------------------------- #
# enumeration
# --------------------------------------------------------------------------- #
def test_enumerate_two_paths():
    g = sample_graph()
    paths = g.enumerate_paths()
    ids = sorted("->".join(n.name for n in nodes) for nodes, _ in paths)
    assert ids == ["start->a->goal", "start->b->goal"]


def test_enumerate_is_cycle_free_and_deterministic():
    # A graph with a back-edge must not loop forever, and repeat runs match.
    nodes = [
        Node("s", "r"),
        Node("x", "a"),
        Node("y", "b"),
        Node("g", "z"),
    ]
    edges = [
        Edge("s", "x"),
        Edge("x", "y"),
        Edge("y", "x"),  # cycle
        Edge("y", "g"),
    ]
    g = PipelineGraph(nodes, edges, start="s", goal="g")
    first = ["->".join(n.name for n in nodes) for nodes, _ in g.enumerate_paths()]
    second = ["->".join(n.name for n in nodes) for nodes, _ in g.enumerate_paths()]
    assert first == ["s->x->y->g"]
    assert first == second


def test_max_paths_limits_results():
    g = sample_graph()
    assert len(g.enumerate_paths(max_paths=1)) == 1


def test_no_path_returns_empty():
    nodes = [Node("s", "r"), Node("g", "z")]
    g = PipelineGraph(nodes, [], start="s", goal="g")
    assert g.enumerate_paths() == []


def test_invalid_start_or_goal_raises():
    g = sample_graph()
    with pytest.raises(KeyError):
        PipelineGraph(g.nodes.values(), [], start="nope", goal="goal")
    with pytest.raises(KeyError):
        PipelineGraph(g.nodes.values(), [], start="start", goal="nope")


def test_edge_unknown_node_raises():
    with pytest.raises(ValueError):
        PipelineGraph(
            [Node("s", "r")], [Edge("s", "ghost")], start="s", goal="ghost"
        )


# --------------------------------------------------------------------------- #
# path aggregation
# --------------------------------------------------------------------------- #
def test_path_cost_aggregation_and_edge_costs():
    nodes = [Node("s", "r"), Node("g", "z", time=2.0, tokens=5)]
    edges = [Edge("s", "g", time=1.0, tokens=3)]
    path = path_from_nodes(nodes, edges)
    # node goal: time 2, tokens 5 ; edge: +1 time, +3 tokens
    assert path["time"] == pytest.approx(3.0)
    assert path["tokens"] == 8
    assert path["id"] == "s->g"
    assert path["steps"] == [
        {"agent": "r", "node": "s"},
        {"agent": "z", "node": "g"},
    ]


# --------------------------------------------------------------------------- #
# integration with PlusCore
# --------------------------------------------------------------------------- #
def test_generator_produces_pluscore_compatible_paths():
    gen = graph_path_generator(sample_graph())
    core = PlusCore(path_generator=gen)
    best = core.run({"x": 1})
    # With unit weights, path 'b' is the global minimum:
    #   B: time 6, tokens 5, risk 0.15, complexity 2 -> 13.15
    #   A: time 2, tokens 10, risk 0.2, complexity 3 -> 15.20
    assert best["id"] == "start->b->goal"
    assert best["time"] == pytest.approx(6.0)
    assert best["tokens"] == 5
    assert [s["agent"] for s in best["steps"]] == ["router", "searcher", "responder"]


def test_both_paths_have_expected_risk():
    gen = graph_path_generator(sample_graph())
    core = PlusCore(path_generator=gen)
    paths = core.generate_candidate_paths({"x": 1})
    risk_by_id = {p["id"]: p["risk"] for p in paths}
    assert risk_by_id["start->a->goal"] == pytest.approx(0.2)
    assert risk_by_id["start->b->goal"] == pytest.approx(0.15)


def test_generator_num_slices_results():
    gen = graph_path_generator(sample_graph())
    assert len(gen({}, 1, None)) == 1
    assert len(gen({}, 0, None)) == 2  # num<=0 -> all


def test_dispatch_over_graph_path():
    log = []

    def router(step):
        log.append(("router", step["node"]))

    def coder(step):
        log.append(("coder", step["node"]))

    def responder(step):
        log.append(("responder", step["node"]))

    agents = {
        "router": router,
        "coder": coder,
        "responder": responder,
        "searcher": lambda s: log.append(("searcher", s["node"])),
    }
    gen = graph_path_generator(sample_graph())
    core = PlusCore(path_generator=gen)
    core.run({"x": 1}, agents=agents, dispatch=True)
    # selected path 'b' visits router, searcher, responder in order
    assert [n for _, n in log] == ["start", "b", "goal"]
    assert [a for a, _ in log] == ["router", "searcher", "responder"]
