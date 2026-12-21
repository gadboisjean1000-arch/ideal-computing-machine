"""Runnable example for the PLUS core orchestrator.

Usage::

    python plus_core/example_use.py

Demonstrates, fully deterministically (no randomness — the candidate paths
come from a real pipeline graph):

1. a :class:`PipelineGraph` describing a 2-branch pipeline (coder vs searcher),
2. its paths enumerated by ``graph_path_generator`` (roadmap #1: this replaces
   the random demo generator with a real traversal),
3. a custom risk law layered on the built-in minimal-cost selection,
4. agent dispatch of the selected path.
"""

from plus_core import MinimalCostLaw, PlusCore, plus_cost
from plus_core.graph import demo_pipeline, graph_path_generator
from plus_core.law import PlusLaw


class LowRiskLaw(PlusLaw):
    """Reject any candidate path whose risk is >= 0.2."""

    def evaluate(self, state) -> bool:
        return state.get("risk", 1.0) < 0.2


def main() -> None:
    log = []

    def coder(step):
        log.append(("coder", step["node"]))

    def searcher(step):
        log.append(("searcher", step["node"]))

    def router(step):
        log.append(("router", step["node"]))

    def responder(step):
        log.append(("responder", step["node"]))

    agents = {
        "router": router,
        "coder": coder,
        "searcher": searcher,
        "responder": responder,
    }

    graph = demo_pipeline()
    core = PlusCore(
        laws=[MinimalCostLaw(max_cost=100.0), LowRiskLaw()],
        cost_weights={"alpha": 1.0, "beta": 0.5, "gamma": 2.0, "delta": 0.1},
        path_generator=graph_path_generator(graph),
    )

    best = core.run({"description": "real pipeline graph"}, agents=agents, dispatch=True)

    print("Candidate paths:")
    for p in core.generate_candidate_paths({"x": 1}):
        print(f"  {p['id']:<28} cost={plus_cost(p, **core.cost_weights):.4f} risk={p['risk']}")
    print("Selected path:", best["id"])
    print("  time       =", best["time"])
    print("  tokens     =", best["tokens"])
    print("  risk       =", best["risk"])
    print("  complexity =", best["complexity"])
    print("  cost       =", round(best["cost"], 4))
    print("Dispatch log:", log)
    print("History size:", len(core.history))

    # Sanity: cost recomputed independently must match the attached cost.
    recomputed = plus_cost(best, **core.cost_weights)
    assert abs(recomputed - best["cost"]) < 1e-9, "attached cost is inconsistent"
    print("Cost check OK:", round(recomputed, 4))


if __name__ == "__main__":
    main()

