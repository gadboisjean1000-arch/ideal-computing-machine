"""PLUS (Path Logical Universal System) — core package.

Provides the foundational classes and utilities for the universal
optimization orchestrator: a minimal-cost, logical-path selection kernel
that can be layered over any multi-layer AI pipeline.

Public API
----------
- :class:`plus_core.core.PlusCore` — the orchestrator (generate → cost →
  filter by laws → select minimal-cost path → optional dispatch).
- :class:`plus_core.law.PlusLaw` — abstract law / gate on a candidate path.
- :class:`plus_core.law.MinimalCostLaw` — concrete law with an optional
  cost ceiling.
- :func:`plus_core.cost.plus_cost` — weighted cost function.
- :func:`plus_core.cost.plus_cost_robust` — robust cost with a variance
  penalty (``mean + k * sigma``).
- :class:`plus_core.graph.PipelineGraph` — a directed pipeline graph whose
  real paths can be enumerated deterministically (roadmap #1), replacing the
  random demo generator.
- :class:`plus_core.semantic.SemanticScorer` — optional plug-in adding an
  implicit "semantic" dimension to the cost (``+ lambda_sem * score``);
  neutral by default, so the base numeric cost is unchanged unless you opt in.

Example
-------
>>> from plus_core import PlusCore, MinimalCostLaw
>>> core = PlusCore(seed=42)
>>> best = core.run({"description": "demo"})
>>> best["id"]
'p...'
"""

from .cost import plus_cost, plus_cost_robust
from .law import MinimalCostLaw, PlusLaw
from .core import NoCompliantPathError, PlusCore
from .graph import Edge, Node, PipelineGraph, graph_path_generator
from .semantic import KeywordScorer, NullScorer, SemanticScorer, extended_cost

__all__ = [
    "PlusCore",
    "PlusLaw",
    "MinimalCostLaw",
    "plus_cost",
    "plus_cost_robust",
    "NoCompliantPathError",
    "PipelineGraph",
    "Node",
    "Edge",
    "graph_path_generator",
    "SemanticScorer",
    "NullScorer",
    "KeywordScorer",
    "extended_cost",
]

__version__ = "0.5.0"
