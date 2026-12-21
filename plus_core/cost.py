"""Weighted cost model for PLUS candidate paths.

A "path" is any object exposing the cost dimensions (``time``, ``tokens``,
``risk``, ``complexity``). Both ``dict``-like and attribute-based objects
are supported. Missing or non-numeric dimensions are treated as ``0`` so a
partial path never crashes the optimizer.
"""

import math
from typing import Any, Mapping

#: Names of the dimensions that contribute to the weighted cost.
COST_DIMENSIONS = ("time", "tokens", "risk", "complexity")

#: Default (unit) weights for each cost dimension.
DEFAULT_WEIGHTS = {"alpha": 1.0, "beta": 1.0, "gamma": 1.0, "delta": 1.0}


def _read(path: Any, key: str, default: float = 0.0) -> float:
    """Read ``key`` from ``path`` as a float.

    Supports ``Mapping`` (dict) objects and arbitrary objects exposing the
    key as an attribute. Any value that cannot be interpreted as a finite
    number falls back to ``default``.
    """
    if isinstance(path, Mapping):
        value = path.get(key, default)
    else:
        value = getattr(path, key, default)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    # Reject NaN / inf so the cost stays finite and comparable.
    if number != number or number in (float("inf"), float("-inf")):
        return default
    return number


def plus_cost(
    path: Any,
    alpha: float = 1.0,
    beta: float = 1.0,
    gamma: float = 1.0,
    delta: float = 1.0,
) -> float:
    """Return the weighted cost of ``path``.

    Parameters
    ----------
    path:
        Object exposing ``time``, ``tokens``, ``risk`` and ``complexity``
        either as mapping keys or attributes.
    alpha, beta, gamma, delta:
        Weights applied respectively to time, tokens, risk and complexity.

    Returns
    -------
    float
        ``alpha*time + beta*tokens + gamma*risk + delta*complexity``.
    """
    return (
        alpha * _read(path, "time")
        + beta * _read(path, "tokens")
        + gamma * _read(path, "risk")
        + delta * _read(path, "complexity")
    )


def plus_cost_robust(path: Any, k: float = 0.0) -> float:
    """Return a robust variant of the cost: mean + k * sigma across the four
    cost dimensions.

    This is a "variance-aware" cost. When the four dimensions disagree
    strongly (large spread), the term ``k * sigma`` penalizes the path,
    favouring more stable / predictable candidates. When ``k == 0`` the
    result is simply the arithmetic mean of the four dimensions, which is
    monotone in every dimension and behaves like a "soft average".

    Parameters
    ----------
    path:
        Object exposing ``time``, ``tokens``, ``risk`` and ``complexity``.
    k:
        Robustness factor. ``0.0`` (default) disables variance penalisation;
        larger values increase the penalty for spread.

    Returns
    -------
    float
        ``mean + k * sigma`` where ``mean`` is the average of the four
        dimensions and ``sigma`` is their population standard deviation.
    """
    t = _read(path, "time")
    tok = _read(path, "tokens")
    r = _read(path, "risk")
    c = _read(path, "complexity")

    mean = (t + tok + r + c) / 4.0
    variance = ((t - mean) ** 2 + (tok - mean) ** 2 + (r - mean) ** 2 + (c - mean) ** 2) / 4.0
    std = math.sqrt(variance) if variance > 0.0 else 0.0
    return mean + k * std
