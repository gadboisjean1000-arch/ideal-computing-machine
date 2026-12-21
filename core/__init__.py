"""Sous-module cœur : moteurs d'analyse spectrale climatique.

Supela calcule ses modes dans le référentiel de l'AXE DE ROTATION TERRESTRE
(axe polaire Nord-Sud) : voir core.earth_axis, exposé ici pour la traçabilité.
"""

from .earth_axis import (
    EARTH_MEAN_RADIUS_KM,
    EARTH_OBLIQUITY_DEG,
    axis_geometry,
    axis_weight,
    colatitude,
    distance_to_axis_km,
)
from .engine import ClimateModeEngine

__all__ = [
    "ClimateModeEngine",
    "axis_geometry",
    "axis_weight",
    "colatitude",
    "distance_to_axis_km",
    "EARTH_MEAN_RADIUS_KM",
    "EARTH_OBLIQUITY_DEG",
]

