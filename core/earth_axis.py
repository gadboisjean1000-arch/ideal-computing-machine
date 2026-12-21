"""Géométrie de l'axe de rotation terrestre (core/earth_axis.py).

Le moteur Supela (ClimateModeEngine) calcule ses modes dans un repère
explicitement aligné sur l'AXE DE ROTATION DE LA TERRE — l'axe des pôles
Nord-Sud — et non dans un repère cartésien abstrait.

Pourquoi l'axe est le bon référentiel physique :
    - Sur une sphère, l'aire d'une maille (lat, lon) est proportionnelle à
      cos(lat) : les méridiens convergent vers les pôles, situés SUR l'axe.
    - La distance d'un point à l'axe de rotation est  d = R · cos(lat) :
        * à l'équateur (lat =  0°) : d = R   → maximal, plan ⊥ à l'axe ;
        * aux pôles   (lat = ±90°) : d = 0   → le point EST sur l'axe.
    - La pondération physique du moteur, √cos(lat), est donc la racine de la
      distance relative à l'axe :  w = √(d / R) = √cos(lat).

Ce module expose cette géométrie axiale de façon traçable et vérifiable
(invariants K3) : colatitude, distance à l'axe, pondération axiale, et
cohérence garantie avec la pondération interne du moteur.

Dépendances : numpy uniquement.
"""

from __future__ import annotations

from typing import Dict

import numpy as np

# --- Constantes terrestres (IUGG / IAU, référentiel J2000) ------------------
EARTH_MEAN_RADIUS_KM: float = 6371.0088       # rayon moyen (IUGG)
EARTH_EQUATORIAL_RADIUS_KM: float = 6378.137  # rayon équatorial
EARTH_POLAR_RADIUS_KM: float = 6356.752       # rayon polaire
EARTH_OBLIQUITY_DEG: float = 23.43656         # inclinaison de l'axe (J2000)


def colatitude(latitudes: "np.ndarray | float") -> np.ndarray:
    """Angle polaire θ mesuré DEPUIS l'axe de rotation (pôle Nord).

    θ = 90° − |lat|  →  0° au pôle (le point est sur l'axe), 90° à l'équateur.
    """
    lat = np.abs(np.asarray(latitudes, dtype=np.float64))
    return 90.0 - lat


def distance_to_axis_km(
    latitudes: "np.ndarray | float",
    radius_km: float = EARTH_MEAN_RADIUS_KM,
) -> np.ndarray:
    """Distance d'un point à l'axe de rotation terrestre : d = R · cos(lat).

    Pôles → 0 (le point est sur l'axe) ; équateur → R (plan ⊥ à l'axe).
    """
    cos_lat = np.cos(np.deg2rad(np.asarray(latitudes, dtype=np.float64)))
    return radius_km * np.clip(cos_lat, 0.0, 1.0)


def axis_weight(latitudes: "np.ndarray | float") -> np.ndarray:
    """Pondération axiale du moteur : w = √cos(lat) = √(d / R).

    Racine de la distance relative à l'axe (conservation de la variance lors
    de la projection sur la sphère). Identique, par construction, à
    ``ClimateModeEngine._compute_lat_weights`` : garantie de cohérence K3.
    """
    cos_lat = np.cos(np.deg2rad(np.asarray(latitudes, dtype=np.float64)))
    # Sur l'axe même (pôles |lat| = 90°), le point EST sur l'axe : l'aire de la
    # maille s'annule, donc le poids est exactement 0. Le résidu virgule
    # flottante de cos(90°) ≈ 6e-17 est ramené à 0 (n'affecte aucune maille
    # réelle : cos(89°) ≈ 0.017 ≫ 1e-12).
    cos_lat = np.where(cos_lat < 1e-12, 0.0, np.clip(cos_lat, 0.0, 1.0))
    return np.sqrt(cos_lat)


def axis_geometry(
    latitudes: "np.ndarray | float",
    radius_km: float = EARTH_MEAN_RADIUS_KM,
) -> Dict[str, object]:
    """Rapport de géométrie axiale traçable (auditabilité K3).

    Pour une grille de latitudes, retourne :
        - ``radius_km``          : rayon de référence ;
        - ``obliquity_deg``      : inclinaison de l'axe terrestre (J2000) ;
        - ``colatitude_deg``     : θ depuis l'axe (0 pôle, 90 équateur) ;
        - ``distance_to_axis_km``: d = R · cos(lat) ;
        - ``axis_weight``        : √cos(lat) (pondération du moteur).
    """
    lat = np.asarray(latitudes, dtype=np.float64)
    return {
        "radius_km": float(radius_km),
        "obliquity_deg": EARTH_OBLIQUITY_DEG,
        "colatitude_deg": colatitude(lat),
        "distance_to_axis_km": distance_to_axis_km(lat, radius_km),
        "axis_weight": axis_weight(lat),
    }
