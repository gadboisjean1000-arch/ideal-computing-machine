"""Moteur d'analyse spectrale et de projection climatique.

Couche Décomposition & Rotation (core/engine.py) du pipeline en 3 couches.
Dépendances uniquement : numpy, xarray, scikit-learn (aucun R / pyEOF).

Conventions mathématiques (ordre strict) :
    1. anomalies   = X - climatologie
    2. pondération = anomalies × √cos(lat)
    3. SVD/PCA     sur la matrice pondérée
    4. dé-pondération uniquement à l'export (unités physiques).
"""

from typing import Dict, Optional, Tuple

import numpy as np
import xarray as xr
from sklearn.decomposition import PCA

from .earth_axis import axis_geometry, axis_weight


class ClimateModeEngine:
    """Calibre des modes EOF (rotation Varimax optionnelle) et projette
    des champs opérationnels sans recalculer la SVD."""

    def __init__(
        self,
        n_modes: int = 5,
        apply_varimax: bool = True,
        gamma: float = 1.0,
        svd_solver: str = "randomized",
        random_state: int = 0,
    ):
        self.n_modes = n_modes
        self.apply_varimax = apply_varimax
        self.gamma = gamma
        self.svd_solver = svd_solver
        self.random_state = random_state

        self.weights_: Optional[np.ndarray] = None
        self.spatial_shape_: Optional[Tuple[int, int]] = None
        self.spatial_mask_: Optional[np.ndarray] = None
        self.mean_field_: Optional[np.ndarray] = None
        self.eofs_: Optional[np.ndarray] = None
        self.pcs_: Optional[np.ndarray] = None
        self.rotation_matrix_: Optional[np.ndarray] = None
        self.explained_variance_ratio_: Optional[np.ndarray] = None
        self.axis_geometry_: Optional[Dict] = None

    @staticmethod
    def _compute_lat_weights(latitudes: np.ndarray) -> np.ndarray:
        """Poids physique √cos(lat) = √(d / R) : pondération AXIALE alignée
        sur l'axe de rotation terrestre (source unique : core.earth_axis).

        d = distance du point à l'axe polaire N-S, R = rayon moyen terrestre.
        Pôles → d = 0 (le point est SUR l'axe) ; équateur → d = R (plan ⊥ axe).
        """
        return axis_weight(latitudes)

    @staticmethod
    def _varimax_rotation(
        loadings: np.ndarray, gamma: float = 1.0,
        max_iter: int = 500, tol: float = 1e-6,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Varimax orthogonal (orthomax de Kaiser). loadings : (features, components).

        Formule de Horst/Kaiser : rotation R maximisant la variance des carrés
        des loadings pondérés. Retourne (loadings tournés, R).
        """
        p, k = loadings.shape
        R = np.eye(k)
        d_old = -np.inf

        for _ in range(max_iter):
            Lambda = loadings @ R                        # (p, k)
            # Terme de centrage de Kaiser (gamma / p)
            Z = Lambda ** 3 - (gamma / p) * (
                Lambda @ np.diag(np.sum(Lambda ** 2, axis=0))
            )
            u, s, vh = np.linalg.svd(loadings.T @ Z)     # (k, k)
            R = u @ vh
            d = np.sum(s)
            if abs(d - d_old) < tol:
                break
            d_old = d

        return loadings @ R, R

    def fit(
        self, da: xr.DataArray,
        lat_name: str = "lat", lon_name: str = "lon", time_name: str = "time",
    ) -> "ClimateModeEngine":
        """Entraîne le modèle sur un jeu historique (ex. réanalyse ERA5)."""
        if da.dims[0] != time_name:
            da = da.transpose(time_name, ...)

        lats = np.asarray(da[lat_name].values, dtype=np.float64)
        n_times = da.sizes[time_name]
        n_lat, n_lon = da.sizes[lat_name], da.sizes[lon_name]
        self.spatial_shape_ = (n_lat, n_lon)

        # Référentiel explicite : géométrie de l'AXE de rotation terrestre (K3).
        # Supela calcule ses modes alignés sur cet axe, pas dans un repère
        # cartésien abstrait. La pondération ci-dessous en découle directement.
        self.axis_geometry_ = axis_geometry(lats)

        # Poids géométriques broadcastés sur la grille (lat, lon)
        w_2d = np.repeat(self._compute_lat_weights(lats)[:, None], n_lon, axis=1)

        data_flat = np.asarray(da.values, dtype=np.float64).reshape(n_times, -1)
        w_flat = w_2d.reshape(-1)

        # Masque des cellules valides (gère NaN / terre-mer)
        valid_mask = ~np.isnan(data_flat[0, :])
        self.spatial_mask_ = valid_mask

        # 1. Climatologie + anomalies
        self.mean_field_ = np.nanmean(data_flat, axis=0)
        anomalies = data_flat[:, valid_mask] - self.mean_field_[valid_mask]

        # 2. Pondération physique
        self.weights_ = w_flat[valid_mask]
        X_weighted = anomalies * self.weights_

        # 3. Décomposition (randomized SVD = out-of-core léger)
        pca = PCA(
            n_components=self.n_modes,
            svd_solver=self.svd_solver,
            random_state=self.random_state,
        )
        raw_pcs = pca.fit_transform(X_weighted)          # (t, k)
        raw_eofs = pca.components_                        # (k, valid)

        # Rotation Varimax optionnelle
        if self.apply_varimax:
            rotated_loadings, R = self._varimax_rotation(
                raw_eofs.T, gamma=self.gamma
            )
            self.eofs_ = rotated_loadings.T               # (k, valid)
            self.rotation_matrix_ = R
            self.pcs_ = raw_pcs @ R                       # (t, k)
            post_var = np.var(self.pcs_, axis=0)
            total = np.sum(pca.explained_variance_)
            self.explained_variance_ratio_ = post_var / total
        else:
            self.eofs_ = raw_eofs
            self.rotation_matrix_ = None
            self.pcs_ = raw_pcs
            self.explained_variance_ratio_ = pca.explained_variance_ratio_

        return self
    def project_operational_run(self, new_field_2d: np.ndarray) -> np.ndarray:
        """Projette un nouveau champ (lat×lon) sur les modes maîtres.

        Multiplication matrice-vecteur BLAS seule : ~µs/ms, sans recalcul SVD.
        Retourne le vecteur d'activation (n_modes,).
        """
        if self.eofs_ is None:
            raise RuntimeError("Modèle non calibré : appeler fit() d'abord.")

        flat = np.asarray(new_field_2d, dtype=np.float64).reshape(-1)
        anomaly = flat[self.spatial_mask_] - self.mean_field_[self.spatial_mask_]
        anomaly_weighted = anomaly * self.weights_
        return self.eofs_ @ anomaly_weighted              # (n_modes,)

    def _export_attrs(self) -> Dict[str, object]:
        """Métadonnées d'export : le référentiel est l'axe de rotation terrestre.

        Expose le rayon moyen et l'obliquité de l'axe pour la traçabilité K3
        (auditabilité physique des modes exportés).
        """
        attrs: Dict[str, object] = {
            "description": "Modes EOF, rotation Varimax, correction cos(lat)",
            "engine": "ClimateModeEngine",
            "axis_reference": "Earth rotation axis (North-South polar axis)",
        }
        axis = self.axis_geometry_
        if axis is not None:
            attrs["earth_mean_radius_km"] = float(axis["radius_km"])
            attrs["earth_obliquity_deg"] = float(axis["obliquity_deg"])
        return attrs

    def to_dataset(self, coords_ref: xr.Dataset) -> xr.Dataset:
        """Reconstruit les motifs spatiaux en unités physiques (dé-pondéré)."""
        n_lat, n_lon = self.spatial_shape_
        modes_map = np.full((self.n_modes, n_lat * n_lon), np.nan)
        unweighted = self.eofs_ / self.weights_           # annule √cos(lat)
        modes_map[:, self.spatial_mask_] = unweighted
        modes_map = modes_map.reshape((self.n_modes, n_lat, n_lon))

        return xr.Dataset(
            data_vars={
                "eof_patterns": (["mode", "lat", "lon"], modes_map),
                "variance_ratio": (["mode"], self.explained_variance_ratio_),
            },
            coords={
                "mode": np.arange(1, self.n_modes + 1),
                "lat": coords_ref["lat"],
                "lon": coords_ref["lon"],
            },
            attrs=self._export_attrs(),
        )


