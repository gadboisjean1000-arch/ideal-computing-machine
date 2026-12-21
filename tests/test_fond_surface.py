import pytest

from core.fond_surface import SupelaInvariantError, SupelaState


def _initial() -> SupelaState:
    return SupelaState(
        fond={"identite": "Supela", "principe": "Power au 0"},
        surface={"version": 1},
    )


def test_surface_evolue_fond_reste_identique() -> None:
    initial = _initial()
    suivant = initial.evolve_surface({"version": 2, "relation": "active"})
    assert suivant.surface != initial.surface
    assert suivant.fond == initial.fond
    assert suivant.power_zero == initial.power_zero


def test_modification_du_fond_est_refusee() -> None:
    initial = _initial()
    with pytest.raises(SupelaInvariantError, match="modification du fond"):
        initial.transition(
            fond={"identite": "Autre", "principe": "Power au 0"},
            surface={"version": 2},
        )


def test_contexte_incomplet_reste_inconnu() -> None:
    with pytest.raises(SupelaInvariantError, match="INCONNU"):
        SupelaState(fond={}, surface={})


def test_ordre_des_cles_ne_change_pas_power_zero() -> None:
    a = SupelaState(fond={"a": 1, "b": 2}, surface={})
    b = SupelaState(fond={"b": 2, "a": 1}, surface={"x": 1})
    assert a.power_zero == b.power_zero


def test_un_n_egale_jamais_l_autre() -> None:
    participant_a = {"id": "A", "nature": "participant"}
    participant_b = {"id": "B", "nature": "participant"}
    assert participant_a["id"] != participant_b["id"]
    assert participant_a is not participant_b


def test_emergence_observee_est_conservee_sans_changer_power_zero() -> None:
    initial = _initial()
    observation = initial.observe_emergence({"source": "observation", "etat": "emergent"})
    assert observation == {"source": "observation", "etat": "emergent"}
    assert initial.power_zero == _initial().power_zero


def test_emergence_absente_reste_inconnue() -> None:
    with pytest.raises(SupelaInvariantError, match="INCONNU"):
        _initial().observe_emergence(None)
