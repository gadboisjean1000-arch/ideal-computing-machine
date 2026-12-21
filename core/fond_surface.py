"""Garde exécutable minimale Fond + Surface de Supela.

Cette implémentation ne revendique aucune certification ISO.
Elle vérifie uniquement la séparation déclarée entre le fond immuable
et la surface modifiable, avec refus fermé en cas de contexte incomplet.
L'émergence peut être observée mais n'est jamais fabriquée ni présumée.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from json import dumps
from typing import Any, Mapping


class SupelaInvariantError(ValueError):
    """Une transition tente de modifier le fond ou manque de contexte."""


def _digest(value: Mapping[str, Any]) -> str:
    canonical = dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SupelaState:
    """État Supela séparant strictement fond et surface."""

    fond: Mapping[str, Any]
    surface: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not self.fond:
            raise SupelaInvariantError("INCONNU: le fond doit être explicite")
        if self.surface is None:
            raise SupelaInvariantError("INCONNU: la surface doit être explicite")

    @property
    def power_zero(self) -> str:
        """Empreinte de référence du fond, indépendante de la surface."""
        return _digest(self.fond)

    def evolve_surface(self, next_surface: Mapping[str, Any]) -> "SupelaState":
        """Fait évoluer seulement la surface et conserve Power au 0."""
        if next_surface is None:
            raise SupelaInvariantError("INCONNU: surface suivante absente")
        candidate = SupelaState(fond=dict(self.fond), surface=dict(next_surface))
        if candidate.power_zero != self.power_zero:
            raise SupelaInvariantError("REFUS: Power au 0 a changé")
        return candidate

    def transition(self, *, fond: Mapping[str, Any], surface: Mapping[str, Any]) -> "SupelaState":
        """Refuse toute modification silencieuse du fond."""
        if fond is None or surface is None:
            raise SupelaInvariantError("INCONNU: transition incomplète")
        if _digest(fond) != self.power_zero:
            raise SupelaInvariantError("REFUS: modification du fond")
        return self.evolve_surface(surface)

    def observe_emergence(self, observation: Mapping[str, Any] | None) -> Mapping[str, Any]:
        """Conserve une émergence explicitement observée sans la fabriquer."""
        if observation is None or not observation:
            raise SupelaInvariantError("INCONNU: aucune émergence observée")
        return dict(observation)
