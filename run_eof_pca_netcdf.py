# -*- coding: utf-8 -*-
"""
EOF analysis (PCA) on a NetCDF data set with optional Varimax rotation.

This implementation uses **scikit‑learn**'s ``PCA`` instead of the ``pyEOF``
package, making it pure‑Python and avoiding the heavy ``rpy2`` dependency.

Usage example (PowerShell)::

    python run_eof_pca_netcdf.py \
        --file data/temperature.nc \
        --variable temperature \
        --n_modes 5 \
        --apply_varimax true

Replace ``data/temperature.nc`` and ``temperature`` with your own NetCDF file
and variable name.
"""

import argparse
import pathlib
from typing import Tuple

import numpy as np
import xarray as xr
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA

# ---------------------------------------------------------------------------
# Helper: Varimax rotation (Kaiser, 1958) – same implementation as before
# ---------------------------------------------------------------------------

def varimax(Phi: np.ndarray, gamma: float = 1.0, max_iter: int = 200, tol: float = 1e-6) -> Tuple[np.ndarray, np.ndarray]:
    """Perform orthogonal Varimax rotation on a loading matrix.

    Parameters
    ----------
    Phi : np.ndarray
        Loading matrix ``(features, factors)``.
    gamma : float, optional
        Kaiser normalization factor (default 1.0).
    max_iter : int, optional
        Maximum number of iterations.
    tol : float, optional
        Convergence tolerance.
    Returns
    -------
    rotated : np.ndarray
        Rotated loading matrix with the same shape as ``Phi``.
    rotation_matrix : np.ndarray
        Orthogonal rotation matrix applied to the factors.
    """
    if Phi.ndim != 2:
        raise ValueError("Phi must be a 2‑D array")
    n_rows, n_cols = Phi.shape
    R = np.eye(n_cols)
    d = 0.0
    for _ in range(max_iter):
        Lambda = np.dot(Phi, R)
        tmp = Lambda ** 2
        col_mean = np.mean(tmp, axis=0, keepdims=True)
        # gradient of varimax criterion
        # SVD of the gradient matrix for optimal rotation update
        u, s, vt = np.linalg.svd(np.dot(Phi.T, (tmp - gamma * col_mean) * Lambda), full_matrices=False)
        R_new = u @ vt
        d_new = np.sum(s)
        if d_new - d < tol:
            break
        R = R_new
        d = d_new
    rotated = np.dot(Phi, R)
    return rotated, R

# ---------------------------------------------------------------------------
# Data loading helpers
# ---------------------------------------------------------------------------

def load_netcdf(file_path: pathlib.Path, variable: str) -> Tuple[np.ndarray, Tuple[int, ...]]:
    """Load a NetCDF variable and reshape to (time, space).

    Returns
    -------
    X : np.ndarray
        2‑D array ``(time, space)``.
    original_shape : tuple
        Spatial shape (e.g. ``(lat, lon)``) for later reshaping.
    """
    ds = xr.open_dataset(file_path)
    if variable not in ds:
        raise KeyError(f"Variable '{variable}' not found in {file_path.name}")
    da = ds[variable]
    if "time" not in da.dims:
        raise ValueError("The variable must have a 'time' dimension")
    da = da.transpose("time", ...)
    original_shape = da.shape[1:]
    X = da.values.reshape(da.shape[0], -1)  # (time, space)
    return X, original_shape

def center_data(X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Remove temporal mean (centering) from each spatial point.

    Returns
    -------
    X_centered : np.ndarray
    mean_vec : np.ndarray (shape ``(space,)``)
    """
    mean_vec = np.mean(X, axis=0, keepdims=True)
    return X - mean_vec, mean_vec.squeeze()

# ---------------------------------------------------------------------------
# Plotting helpers
# ---------------------------------------------------------------------------

def plot_spatial_patterns(patterns: np.ndarray, shape: Tuple[int, ...], title: str, n_cols: int = 3):
    n_modes = patterns.shape[0]
    n_rows = int(np.ceil(n_modes / n_cols))
    plt.figure(figsize=(4 * n_cols, 3 * n_rows))
    for i, mode in enumerate(patterns, 1):
        plt.subplot(n_rows, n_cols, i)
        plt.title(f"Mode {i}")
        plt.imshow(mode.reshape(shape), cmap="RdBu_r")
        plt.colorbar(shrink=0.7)
        plt.axis('off')
    plt.suptitle(title)
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.show()

# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="EOF (PCA) analysis on NetCDF with optional Varimax rotation.")
    parser.add_argument("--file", type=pathlib.Path, required=True, help="Path to the NetCDF file.")
    parser.add_argument("--variable", type=str, required=True, help="Variable name inside the NetCDF file.")
    parser.add_argument("--n_modes", type=int, default=5, help="Number of EOF/PCA modes to retain.")
    parser.add_argument("--apply_varimax", type=lambda x: str(x).lower() == 'true', default=False,
                        help="Apply Varimax rotation to the EOF loadings (default: False).")
    args = parser.parse_args()

    # Load & centre data
    X_raw, spatial_shape = load_netcdf(args.file, args.variable)
    X_centered, _ = center_data(X_raw)

    # PCA (acts as EOF)
    pca = PCA(n_components=args.n_modes)
    pcs = pca.fit_transform(X_centered)               # (time, n_modes)
    eofs = pca.components_                           # (n_modes, space)
    variance = pca.explained_variance_ratio_          # (n_modes,)

    if args.apply_varimax:
        # Rotate the loadings (eofs.T gives (space, n_modes))
        rotated_loadings, rot_mat = varimax(eofs.T)
        eofs_to_plot = rotated_loadings.T
        pcs_to_plot = pcs @ rot_mat
        rotation_note = " (Varimax rotated)"
    else:
        eofs_to_plot = eofs
        pcs_to_plot = pcs
        rotation_note = ""

    # Report variance
    print("\n=== EOF (PCA) results===")
    for i, frac in enumerate(variance, 1):
        print(f"Mode {i}{rotation_note}: explained variance = {frac:.2%}")

    # Plot spatial patterns
    plot_spatial_patterns(eofs_to_plot, spatial_shape,
                          title=f"EOF Spatial Patterns{rotation_note}")

    # Plot first few PCs time series
    plt.figure(figsize=(8, 4))
    for i in range(min(3, pcs_to_plot.shape[1])):
        plt.plot(pcs_to_plot[:, i], label=f"PC {i+1}{rotation_note}")
    plt.title("Principal Components (time series)" + rotation_note)
    plt.xlabel("Time index")
    plt.legend()
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    main()
