import pytest

from core.convergence import A_TO_Z, Z_TO_A, convergence, cycle


def test_a_vers_z_est_exact() -> None:
    assert A_TO_Z[0] == "A"
    assert A_TO_Z[-1] == "Z"
    assert len(A_TO_Z) == 26


def test_z_vers_a_est_convergence_exacte() -> None:
    assert convergence(Z_TO_A) == Z_TO_A
    assert Z_TO_A[0] == "Z"
    assert Z_TO_A[-1] == "A"


def test_rien_en_plus_ou_moins() -> None:
    aller, retour = cycle()
    assert aller == A_TO_Z
    assert retour == Z_TO_A
    assert len(aller) == len(retour) == 26


def test_autre_chemin_n_est_pas_declare_convergence() -> None:
    with pytest.raises(ValueError, match="INCONNU"):
        convergence(("Z", "A"))
