"""Laws (gates) applied to PLUS candidate paths before selection.

A :class:`PlusLaw` is a boolean predicate evaluated on a single candidate
path (or an abstract *state*). It never mutates the path. Selection of the
minimal-cost path is the orchestrator's job (:class:`plus_core.core.PlusCore`);
laws only decide which candidates are *admissible*.

The original implementation crashed on ``dict`` paths because it accessed
``state.min_cost`` and ``state.cost`` as attributes. This version reads the
cost dimension through a helper that supports both ``Mapping`` and
attribute-based objects, so the same law works regardless of path type.
"""

import abc
from typing import Any, Mapping


def _read_cost(state: Any, default: float = float("inf")) -> float:
    """Read the ``cost`` dimension of ``state`` (mapping key or attribute)."""
    if isinstance(state, Mapping):
        value = state.get("cost", default)
    else:
        value = getattr(state, "cost", default)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number or number in (float("inf"), float("-inf")):
        return default
    return number


class PlusLaw(abc.ABC):
    """Abstract base class for a PLUS optimization law.

    Subclasses implement :meth:`evaluate`, returning ``True`` when the given
    state complies with the law and ``False`` otherwise.
    """

    @abc.abstractmethod
    def evaluate(self, state: Any) -> bool:
        """Return ``True`` if ``state`` complies with this law."""
        raise NotImplementedError


class MinimalCostLaw(PlusLaw):
    """Admissibility gate enforcing a cost ceiling on a candidate path.

    The absolute selection of the cheapest path is performed by the
    orchestrator, not here. This law only rejects paths whose ``cost``
    exceeds an optional ceiling, and always rejects paths that do not expose
    a finite, readable cost.

    Parameters
    ----------
    max_cost:
        Optional inclusive upper bound on the path cost. When ``None``
        (default) any finite cost is admissible.
    """

    def __init__(self, max_cost: float | None = None) -> None:
        self.max_cost = max_cost

    def evaluate(self, state: Any) -> bool:
        # A path that does not expose a finite cost is not admissible.
        cost = _read_cost(state, default=float("inf"))
        if cost == float("inf"):
            return False
        if self.max_cost is not None:
            return cost <= self.max_cost
        return True
