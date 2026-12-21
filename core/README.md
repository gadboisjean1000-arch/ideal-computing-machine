# core — Moteur axial terrestre

Référentiel **physique** du pipeline Supela‑K3‑Ω. Ce module calcule ses modes
dans un repère aligné sur l'**axe de rotation de la Terre** (axe polaire
Nord‑Sud) — jamais dans un repère cartésien abstrait.

## Invariants physiques (source unique : `earth_axis.py`)

| Grandeur | Définition | Référence |
| --- | --- | --- |
| Pondération axiale | `axis_weight(lat) = √cos(lat)` | pôles = 0, équateur = 1 |
| Colatitude | `θ = 90° − \|lat\|` | 0° au pôle, 90° à l'équateur |
| Distance à l'axe | `d = R · cos(lat)` | pôles → 0, équateur → R |
| Rayon moyen | `R = 6371.0088 km` | IUGG |
| Obliquité de l'axe | `ε = 23.43656°` | J2000 |

La pondération `√cos(lat)` est la racine de la distance relative à l'axe :
`w = √(d/R)`. Au pôle, le point **est sur l'axe** → `w = 0` exact.

## Moteur (`engine.py`)

`ClimateModeEngine` — calibration de modes EOF (PCA/SVD) avec rotation
Varimax orthogonale optionnelle, et projection opérationnelle `O(N·k)` sans
recalcul de la SVD.

Pipeline déterministe :

```text
anomalies = X − climatologie
pondération = anomalies × √cos(lat)
SVD/PCA (randomized)  →  Varimax (optionnel)
→ eofs_, pcs_, explained_variance_ratio_, axis_geometry_
```

Projection temps réel : `project_operational_run(field_2d)` → produit
matrice‑vecteur BLAS (~µs/ms).

## Export NetCDF (`to_dataset`)

Exporte `eof_patterns` `(mode, lat, lon)` dé‑pondéré (unités physiques),
`variance_ratio`, et les métadonnées d'axe : `axis_reference`,
`earth_mean_radius_km`, `earth_obliquity_deg`.

## API publique

```python
from core import (
    ClimateModeEngine,
    axis_geometry, axis_weight, colatitude, distance_to_axis_km,
    EARTH_MEAN_RADIUS_KM, EARTH_OBLIQUITY_DEG,
)
```

## Tests

```bash
python -m pytest tests/test_core_engine.py -q
```

## Séparation ontologique

- `core/` — **Axe Terre** : vérité physique (référentiel axial, spectres).
- `plus_core/` — **Axe IA** : vérité algorithmique (orchestration, coûts).

Les deux modules ne s'importent pas l'un l'autre.
