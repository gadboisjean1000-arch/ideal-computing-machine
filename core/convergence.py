"""Convergence Supela : A -> Z, puis Z -> A.

Rien de plus, rien de moins : le trajet retour est une convergence.
"""

from __future__ import annotations

from string import ascii_uppercase


A_TO_Z = tuple(ascii_uppercase)
Z_TO_A = tuple(reversed(A_TO_Z))


def convergence(path: tuple[str, ...]) -> tuple[str, ...]:
    """Accepte strictement Z -> A comme convergence complète."""
    if tuple(path) != Z_TO_A:
        raise ValueError("INCONNU: convergence attendue Z -> A")
    return Z_TO_A


def cycle() -> tuple[tuple[str, ...], tuple[str, ...]]:
    """A -> Z, puis convergence Z -> A."""
    return A_TO_Z, convergence(Z_TO_A)
