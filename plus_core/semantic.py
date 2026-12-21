"""Optional semantic dimension for the PLUS cost model (the "non-dit").

Motivation
----------
The base cost (``plus_cost``) only sees *explicit* numeric dimensions
(time, tokens, risk, complexity). Many real decisions also depend on
*implicit* or *semantic* signals — business context, compliance, how close a
step is to something already known, whether a description hints at trouble —
that are not written down as numbers.

This module makes that dimension **explicit and optional**. It does **not**
pretend to understand semantics by itself: a scorer is a *plug-in* you
supply (an LLM call, an embedding similarity, a business rule, ...). When no
scorer is provided the dimension is neutral (``0.0``) and behaviour is
identical to the base model.

Cost integration
----------------
The extended cost is::

    cost(path) = plus_cost(path, ...) + lambda_sem * scorer.score(path)

``lambda_sem`` (a.k.a. ``λ``) is the weight of the semantic term:
``0`` ignores it, larger values let the implicit dimension dominate.

Honesty note
------------
:class:`KeywordScorer` shipped here is a **rudimentary** stand-in used only
to demonstrate the mechanism and to keep tests deterministic. Matching a
substring in a description is *not* semantic understanding. Replace it with a
real scorer for any serious use.
"""

from __future__ import annotations

import abc
from typing import Any, Mapping, Sequence


class SemanticScorer(abc.ABC):
    """A plug-in that maps a candidate path to a non-negative semantic cost.

    Higher means "more semantic cost / less desirable". Implementations must
    be deterministic to keep PLUS reproducible and testable.
    """

    @abc.abstractmethod
    def score(self, path: Mapping[str, Any]) -> float:
        """Return a non-negative semantic cost for ``path``."""
        raise NotImplementedError


class NullScorer(SemanticScorer):
    """Neutral scorer: always ``0.0``. This is the default.

    Using it (or leaving the scorer unset) keeps the base cost unchanged.
    """

    def score(self, path: Mapping[str, Any]) -> float:
        return 0.0


class KeywordScorer(SemanticScorer):
    """Rudimentary demonstration scorer — **not** real semantics.

    Adds ``penalty`` once for every configured keyword found (case
    -insensitive) in the path's ``description`` text. It exists only to
    exercise the semantic dimension in examples and tests. Swap it for a
    genuine scorer (LLM / embeddings / rules) in production.
    """

    def __init__(self, keywords: Sequence[str], penalty: float = 0.5, cap: float | None = None) -> None:
        if penalty < 0:
            raise ValueError("penalty must be >= 0")
        self.keywords = [k.lower() for k in keywords]
        self.penalty = float(penalty)
        self.cap = cap

    def score(self, path: Mapping[str, Any]) -> float:
        text = str(path.get("description", "")).lower()
        hits = sum(1 for kw in self.keywords if kw in text)
        value = hits * self.penalty
        if self.cap is not None:
            value = min(value, self.cap)
        return float(value)


def extended_cost(
    path: Mapping[str, Any],
    base_cost: float,
    scorer: SemanticScorer | None = None,
    lambda_sem: float = 0.0,
) -> float:
    """Combine the base numeric cost with the optional semantic term.

    Parameters
    ----------
    path:
        The candidate path (may carry a ``description`` the scorer reads).
    base_cost:
        The already-computed :func:`plus_core.cost.plus_cost` value.
    scorer:
        A :class:`SemanticScorer`. ``None`` (or a :class:`NullScorer`) makes
        the semantic term vanish.
    lambda_sem:
        Weight of the semantic term (``λ``). ``0`` disables it entirely.
    """
    if scorer is None or lambda_sem == 0.0:
        return base_cost
    return base_cost + lambda_sem * scorer.score(path)
