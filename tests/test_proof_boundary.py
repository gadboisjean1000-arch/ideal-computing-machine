import pytest

from core.proof_boundary import ProofClaim, ProofStatus, borne


def test_avec_preuve_reste_prouve_dans_son_perimetre() -> None:
    claim = ProofClaim("x", "P", preuve="preuve-admissible")
    assert borne(claim) == claim
    assert claim.statut is ProofStatus.PROUVE


def test_sans_preuve_reste_inconnu() -> None:
    claim = ProofClaim("x", "P")
    assert borne(claim) == claim
    assert claim.statut is ProofStatus.INCONNU


def test_inconnu_ne_retrograde_pas_une_autre_preuve() -> None:
    prouve = ProofClaim("x", "P", preuve="preuve-admissible")
    inconnu = ProofClaim("y", "P")
    assert prouve.statut is ProofStatus.PROUVE
    assert inconnu.statut is ProofStatus.INCONNU


def test_perimetre_absent_reste_inconnu_et_est_refuse() -> None:
    with pytest.raises(ValueError, match="INCONNU"):
        borne(ProofClaim("x", "", preuve="preuve-admissible"))
