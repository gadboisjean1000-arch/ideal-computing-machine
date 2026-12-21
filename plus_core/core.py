"""PLUS core orchestrator.

Pipeline for every call to :meth:`PlusCore.run`::

    generate candidate paths  ->  attach weighted cost  ->  keep law-compliant
    ->  select minimal cost  ->  (optional) dispatch to agents
    ->  record in history

Design notes / fixes vs. the original draft
--------------------------------------------
* **Determinism** — the candidate generator seeds a private ``random.Random``
  instance, so passing the same ``seed`` and ``state`` yields reproducible
  paths. This is required for testability and for the "opposable / sealed"
  guarantees of the surrounding Supela-K3-Omega framework.
* **Cost is attached** — the original computed the cost but never wrote it
  back on the path, while the law read it from the path. Now every scored
  path carries a ``"cost"`` key before laws are evaluated.
* **Audit trail** — ``history`` records every selected path, whether or not
  ``dispatch`` was requested.
* **Injectable generator** — pass ``path_generator`` to replace the random
  demo generator with a real walk over your pipeline graph.
* **Fail-closed on empty candidate set** — raises instead of silently
  returning a bogus path.
"""

import math
import random
from typing import Any, Callable, Mapping, Optional

from .cost import plus_cost, plus_cost_robust, _read
from .law import MinimalCostLaw, PlusLaw
from .semantic import NullScorer, SemanticScorer, extended_cost

#: A candidate path is a mapping carrying at least the cost dimensions.
Path = Mapping[str, Any]


class NoCompliantPathError(RuntimeError):
    """Raised when no candidate path satisfies the configured laws."""


class PlusCore:
    """Orchestrator that selects the minimal-cost, law-compliant path."""

    def __init__(
        self,
        laws: Optional[list] = None,
        cost_weights: Optional[dict] = None,
        seed: Optional[int] = None,
        path_generator: Optional[Callable] = None,
        scorer: Optional[SemanticScorer] = None,
        lambda_sem: float = 0.0,
        robust_factor: float = 0.0,
    ) -> None:
        """
        Parameters
        ----------
        laws:
            List of :class:`PlusLaw` instances. ``None`` defaults to a single
            :class:`MinimalCostLaw` with no ceiling.
        cost_weights:
            Mapping with keys ``alpha``, ``beta``, ``gamma``, ``delta``.
        seed:
            Seed for the internal RNG used by the *demo* generator. ``None``
            keeps per-instance entropy; set it for reproducible runs.
        path_generator:
            Optional callable ``f(state, num, rng) -> list[Path]`` that
            overrides the random demo generator.
        scorer:
            Optional :class:`~plus_core.semantic.SemanticScorer` adding an
            implicit "semantic" dimension to the cost. ``None`` (default)
            keeps the base numeric cost unchanged.
        lambda_sem:
            Weight (``λ``) of the semantic term. ``0.0`` (default) disables
            it even when a scorer is provided; larger values let the implicit
            dimension dominate the selection.
        robust_factor:
            Robustness factor ``k`` for the variance-aware cost
            :func:`plus_cost_robust` (``mean + k * sigma``). ``0.0`` (default)
            disables robust costing — identical behaviour to v0.4.x. Set
            ``k > 0`` to prefer candidates whose four cost dimensions are
            consistent (low standard deviation).
        """
        self.laws = list(laws) if laws is not None else [MinimalCostLaw()]
        if cost_weights is None:
            cost_weights = {"alpha": 1.0, "beta": 1.0, "gamma": 1.0, "delta": 1.0}
        self.cost_weights = dict(cost_weights)
        self._seed = seed
        self._rng = random.Random(seed)
        self._path_generator = path_generator
        self.scorer = scorer if scorer is not None else NullScorer()
        self.lambda_sem = float(lambda_sem)
        self.robust_factor = float(robust_factor)
        self.history = []  # audit trail of selected paths

    # ------------------------------------------------------------------ #
    # Generation
    # ------------------------------------------------------------------ #
    def generate_candidate_paths(self, state: Any, num: int = 5) -> list:
        """Generate ``num`` candidate paths for ``state``.

        If a ``path_generator`` was supplied at construction time it is used;
        otherwise a deterministic-when-seeded random demo generator runs.
        """
        if self._path_generator is not None:
            return list(self._path_generator(state, num, self._rng))
        candidates = []
        for i in range(num):
            candidates.append(
                {
                    "id": f"p{i}",
                    "time": round(self._rng.uniform(0.1, 5.0), 6),
                    "tokens": self._rng.randint(10, 200),
                    "risk": round(self._rng.random(), 6),
                    "complexity": self._rng.randint(1, 10),
                    "steps": [],
                }
            )
        return candidates

    # ------------------------------------------------------------------ #
    # Evaluation
    # ------------------------------------------------------------------ #
    def evaluate_paths(self, paths: list) -> list:
        """Attach the weighted cost to each path and return scored pairs.

        The cost is the base numeric :func:`plus_cost` plus the optional
        semantic term ``lambda_sem * scorer.score(path)``. When the path is a
        dict it gains ``"cost"`` (total), ``"base_cost"`` and
        ``"semantic_cost"`` keys so laws and the audit trail can inspect each
        part. When ``robust_factor > 0`` it additionally records the variance
        components (``time_std``, ``tokens_std``, ``risk_std``,
        ``complexity_std``, ``_mean``) and the robust cost
        (``robust_cost``).

        Returns a list of ``(path, cost)`` tuples.
        """
        scored = []
        for path in paths:
            base = plus_cost(path, **self.cost_weights)
            robust = plus_cost_robust(path, self.robust_factor) if self.robust_factor else None
            cost = extended_cost(path, base, self.scorer, self.lambda_sem)
            if isinstance(path, dict):
                # Copy so the caller's object is never mutated.
                path = {
                    **path,
                    "base_cost": base,
                    "semantic_cost": round(cost - base, 6),
                    "cost": cost,
                }
                if robust is not None:
                    t = _read(path, "time")
                    tok = _read(path, "tokens")
                    r = _read(path, "risk")
                    c = _read(path, "complexity")
                    mean = (t + tok + r + c) / 4.0
                    variance = ((t - mean) ** 2 + (tok - mean) ** 2 + (r - mean) ** 2 + (c - mean) ** 2) / 4.0
                    std = math.sqrt(variance) if variance > 0.0 else 0.0
                    path["time_std"] = abs(t - mean)
                    path["tokens_std"] = abs(tok - mean)
                    path["risk_std"] = abs(r - mean)
                    path["complexity_std"] = abs(c - mean)
                    path["_mean"] = mean
                    path["_std"] = std
                    path["robust_cost"] = robust
            scored.append((path, cost))
        return scored


    # ------------------------------------------------------------------ #
    # Selection
    # ------------------------------------------------------------------ #
    def select_best_path(self, scored_paths: list) -> Any:
        """Return the minimal-cost path among those satisfying all laws.

        Raises
        ------
        NoCompliantPathError
            If the candidate set is empty or no path satisfies every law.
        """
        if not scored_paths:
            raise NoCompliantPathError("no candidate paths were generated")

        compliant = [
            (path, cost)
            for path, cost in scored_paths
            if all(law.evaluate(path) for law in self.laws)
        ]
        if not compliant:
            raise NoCompliantPathError(
                f"none of {len(scored_paths)} candidate path(s) satisfied the laws"
            )

        # Deterministic tie-break: lowest cost, then lowest id if present.
        best_path, _ = min(
            compliant,
            key=lambda pc: (pc[1], str(pc[0].get("id", ""))),
        )
        return best_path

    # ------------------------------------------------------------------ #
    # Dispatch
    # ------------------------------------------------------------------ #
    def dispatch(self, best_path: Any, agents: Mapping) -> Any:
        """Route each step of ``best_path`` to the matching agent callable.

        ``agents`` maps ``agent_name -> callable``. Each step in
        ``best_path["steps"]`` is expected to carry an ``"agent"`` key.
        Unknown or missing agents are skipped (no crash).
        """
        for step in best_path.get("steps", []):
            agent_name = step.get("agent")
            if agent_name and agent_name in agents:
                agents[agent_name](step)
        return best_path

    # ------------------------------------------------------------------ #
    # Run
    # ------------------------------------------------------------------ #
    def run(
        self,
        state: Any,
        agents: Optional[Mapping] = None,
        dispatch: bool = False,
    ) -> Any:
        """Generate, cost, filter, select, optionally dispatch, and record.

        Returns the selected path. The selected path is always appended to
        ``self.history`` for auditability.
        """
        candidates = self.generate_candidate_paths(state)
        scored = self.evaluate_paths(candidates)
        best = self.select_best_path(scored)
        if dispatch and agents:
            self.dispatch(best, agents)
        self.history.append(best)
        return best
