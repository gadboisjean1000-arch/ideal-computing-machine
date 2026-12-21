# PLUS core (`plus_core`)

**PLUS — Path Logical Universal System.** A minimal-cost, law-gated path
selection kernel. It sits *above* your AI layers and decides, for a given
state, which execution path to take — the one with the lowest weighted cost
among those that satisfy every configured law.

It is deliberately small and dependency-free (standard library only).

## Séparation ontologique (K3‑Ω)

`plus_core/` is the **Axe IA** — algorithmic truth (orchestration, cost
graphs, gating, robustness). It is deliberately decoupled from `core/`
(the **Axe Terre** — physical axial truth). The two modules never import
each other; each is independently validatable.

## Install / import

The package lives at the repository root. From the repo root:

```python
from plus_core import PlusCore, MinimalCostLaw, plus_cost
from plus_core.core import NoCompliantPathError
```

## Pipeline

Every `PlusCore.run(state)` does:

```text
generate candidate paths
  -> attach weighted cost to each
  -> keep only paths satisfying every law
  -> select the minimal-cost path (deterministic tie-break by id)
  -> (optional) dispatch steps to agents
  -> append to history
```

## Quick start

```python
from plus_core import PlusCore

core = PlusCore(seed=42)          # seed => reproducible candidate paths
best = core.run({"description": "my pipeline"})
print(best["id"], best["cost"])
```

## Cost model

`plus_cost(path, alpha, beta, gamma, delta)` returns:

```text
alpha*time + beta*tokens + gamma*risk + delta*complexity
```

A path may be a `dict` or any object exposing those four attributes. Missing
or non-numeric dimensions count as `0`; `NaN`/`inf` are sanitized to `0`.

## Laws

A **law** is a boolean gate on a single candidate path (`evaluate(state) ->
bool`). Selection of the cheapest path is the orchestrator's job; laws only
decide admissibility.

- `MinimalCostLaw(max_cost=None)` — admits paths with a finite cost, and if
  `max_cost` is set, paths whose cost is `<= max_cost`.
- Subclass `PlusLaw` for domain invariants (e.g. `risk < 0.5`).

If **no** candidate satisfies all laws, `run()` raises
`NoCompliantPathError` (fail-closed).

## Determinism & audit

- The demo generator uses a private, seeded `random.Random`; same `seed` +
  `state` → same paths. Set `seed=None` for per-instance entropy.
- `core.history` records every selected path (even without dispatch), for an
  audit trail.

## Custom generator (real pipelines)

Replace the random demo generator with a walk over your own graph:

```python
def my_generator(state, num, rng):
    return [
        {"id": "a", "time": 1.0, "tokens": 10, "risk": 0.1, "complexity": 2,
         "steps": [{"agent": "coder"}]},
        # ...
    ]

core = PlusCore(seed=1, path_generator=my_generator)
best = core.run(state, agents={"coder": fn}, dispatch=True)
```

Each step dict should carry an `"agent"` key matching a key in the `agents`
mapping passed to `run`.

## Real pipeline graphs (roadmap #1)

Instead of the random demo generator, describe your pipeline as a directed
graph and let PLUS enumerate its paths deterministically (no randomness):

```python
from plus_core import (
    PipelineGraph, Node, Edge, graph_path_generator, PlusCore,
)

graph = PipelineGraph(
    nodes=[
        Node("start", "router"),
        Node("code", "coder", time=1.0, tokens=10, risk=0.10, complexity=2),
        Node("search", "searcher", time=5.0, tokens=5, risk=0.05, complexity=1),
        Node("respond", "responder", time=1.0, risk=0.10, complexity=1),
    ],
    edges=[
        Edge("start", "code"),
        Edge("start", "search"),
        Edge("code", "respond"),
        Edge("search", "respond"),
    ],
    start="start",
    goal="respond",
)

core = PlusCore(path_generator=graph_path_generator(graph))
best = core.run(state)          # -> the minimal-cost start->goal path
print(best["id"], best["cost"], best["steps"])
```

- `PipelineGraph.enumerate_paths()` returns every simple (cycle-free) path
  from `start` to `goal` as `(nodes, edges)`; it is deterministic.
- `Node` carries per-step cost dimensions + the `agent` that runs it; `Edge`
  can add hand-off cost on top.
- Each produced path dict is PlusCore-compatible (`id`, cost dimensions,
  `steps` with `"agent"`), so laws and dispatch work unchanged.
- `graph_path_generator(graph, max_paths=None)` builds the callable to pass as
  `path_generator=`; `demo_pipeline()` returns a ready-made example graph.

## Optional semantic dimension (the "non-dit")

The base cost only sees explicit numbers. Some decisions also depend on
*implicit* signals (business context, compliance, hints in a description).
You can add an optional semantic term:

```text
cost(path) = plus_cost(path, ...) + lambda_sem * scorer.score(path)
```

- **Neutral by default.** With no scorer (`scorer=None`) or `lambda_sem=0`,
  behaviour is identical to the base model — nothing changes unless you opt in.
- **You supply the scorer.** PLUS does not "understand" semantics; you plug in
  a `SemanticScorer` (an LLM call, embedding similarity, a business rule…).
  `KeywordScorer` shipped here is a *rudimentary* stand-in for demos/tests —
  substring matching is **not** real understanding; replace it for serious use.
- Each scored dict records `base_cost`, `semantic_cost` and total `cost` for
  auditability.

```python
from plus_core import PlusCore, KeywordScorer

core = PlusCore(
    path_generator=graph_path_generator(graph),
    scorer=KeywordScorer(["risky", "deprecated"], penalty=1.0),  # demo only
    lambda_sem=3.0,                                             # weight of the term
)
best = core.run(state)
print(best["id"], best["base_cost"], best["semantic_cost"], best["cost"])
```

## Tests & example

```bash
# from the repo root
python -m pytest tests/test_plus_core.py tests/test_plus_core_graph.py tests/test_plus_core_semantic.py -q
python plus_core/example_use.py
```
