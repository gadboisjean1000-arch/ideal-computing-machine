"""Borne de preuve Supela : rien de plus, rien de moins."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ProofStatus(str, Enum):
    PROUVE = "PROUVE"
    INCONNU = "INCONNU"


@dataclass(frozen=True)
class ProofClaim:
    proposition: str
    perimetre: str
    preuve: str | None = None

    @property
    def statut(self) -> ProofStatus:
        return ProofStatus.PROUVE if self.preuve else ProofStatus.INCONNU


def borne(claim: ProofClaim) -> ProofClaim:
    """Retourne strictement la proposition et son périmètre, sans ajout ni retrait."""
    if not claim.proposition or not claim.perimetre:
        raise ValueError("INCONNU: proposition et périmètre doivent être explicites")
    return claim
