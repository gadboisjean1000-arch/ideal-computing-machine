# -*- coding: utf-8 -*-
"""
Pure‑Python EOF analysis on a NetCDF data set with Varimax rotation.

The script:
1️⃣ Loads a NetCDF file (using *xarray* for convenience).
2️⃣ Flattens the spatial dimensions so the data matrix has shape ``(time, space)``.
3️⃣ Centers the data (removes the temporal mean).
4️⃣ Computes Empirical Orthogonal Functions (EOF) via scikit-learn's ``PCA``
   (EOF analysis is the PCA of the covariance matrix; this avoids the heavy
   ``pyEOF``/``rpy2`` dependency and needs no R installation).
5️⃣ Applies a Varimax rotation to the leading EOF modes (optional, controlled by ``apply_varimax``).
6️⃣ Plots the original and rotated EOF spatial patterns and the associated PCs.

The implementation is self‑contained – the Varimax routine is written from
scratch using only NumPy, so no extra third‑party package is required.

Usage example (from the repository root)::

    $ python run_eof_varimax_netcdf.py \
        --file data/temperature.nc \
        --variable temperature \
        --n_modes 5 \
        --apply_varimax true

Replace ``data/temperature.nc`` and ``temperature`` with your own file/variable.
"""

import argparse
import pathlib
import sys
from typing import Tuple

import numpy as np
import xarray as xr
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA

# EOF analysis ≙ PCA on a 2‑D array ``X`` with shape (time, space).
# scikit‑learn is used instead of pyEOF so no R / rpy2 runtime is required.

# ---------------------------------------------------------------------------
# Helper: Varimax rotation (Kaiser, 1958)
# ---------------------------------------------------------------------------

def varimax(Phi: np.ndarray, gamma: float = 1.0, max_iter: int = 200, tol: float = 1e-6) -> Tuple[np.ndarray, np.ndarray]:
    """Perform Varimax (orthogonal) rotation on a loading matrix.

    Parameters
    ----------
    Phi : np.ndarray
        Loading matrix of shape (features, factors).  In our case ``features`` is the
        number of spatial points and ``factors`` the number of EOF modes.
    gamma : float, optional
        Kaiser normalization factor (default 1.0 – classic Varimax).
    max_iter : int, optional
        Maximum number of iterations.
    tol : float, optional
        Convergence tolerance.

    Returns
    -------
    rotated : np.ndarray
        Rotated loading matrix with the same shape as ``Phi``.
    rotation_matrix : np.ndarray
        The orthogonal rotation matrix applied to the factors.
    """
    if Phi.ndim != 2:
        raise ValueError("Phi must be a 2‑D array")
    n_rows, n_cols = Phi.shape
    # Initialize the rotation matrix as the identity matrix
    R = np.eye(n_cols)
    d = 0
    for i in range(max_iter):
        # Apply current rotation
        Lambda = np.dot(Phi, R)
        # Compute the Kaiser‑normalized loadings
        tmp = Lambda ** 2
        col_mean = np.mean(tmp, axis=0, keepdims=True)
        # Gradient of the Varimax criterion
        # SVD of the gradient matrix (to obtain the optimal rotation update)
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
# Main EOF workflow
# ---------------------------------------------------------------------------

def load_netcdf(file_path: pathlib.Path, variable: str) -> Tuple[np.ndarray, Tuple[int, ...]]:
    """Load a NetCDF variable and reshape it to (time, space).

    Returns
    -------
    X : np.ndarray
        2‑D array ``(time, space)`` ready for EOF analysis.
    original_shape : tuple
        The original spatial shape (e.g. ``(lat, lon)``) for later un‑flattening.
    """
    ds = xr.open_dataset(file_path)
    if variable not in ds:
        raise KeyError(f"Variable '{variable}' not found in {file_path.name}")
    da = ds[variable]
    # Ensure the first dimension is time
    if "time" not in da.dims:
        raise ValueError("The variable must have a 'time' dimension")
    # Move time to the first axis (time, ...)
    da = da.transpose("time", ...)
    # Store the original spatial dimensions (everything after time)
    original_shape = da.shape[1:]
    # Flatten spatial dimensions to a single axis
    X = da.values.reshape(da.shape[0], -1)
    return X, original_shape


def center_data(X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Remove the temporal mean from each spatial point.

    Returns
    -------
    X_centered : np.ndarray
        Mean‑removed data.
    mean_vec : np.ndarray
        The temporal mean (shape ``(space,)``) that can be added back if needed.
    """
    mean_vec = np.mean(X, axis=0, keepdims=True)
    return X - mean_vec, mean_vec.squeeze()


def plot_spatial_patterns(patterns: np.ndarray, shape: Tuple[int, ...], title: str, n_cols: int = 3):
    """Utility to plot spatial EOF/rotated patterns.

    Parameters
    ----------
    patterns : np.ndarray
        Array of shape (n_modes, space).
    shape : tuple
        Original spatial shape used to reshape each pattern.
    title : str
        Plot title.
    n_cols : int
        Number of columns in the figure grid.
    """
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


def main() -> None:
    parser = argparse.ArgumentParser(description="EOF analysis on a NetCDF variable with optional Varimax rotation.")
    parser.add_argument("--file", type=pathlib.Path, required=True, help="Path to the NetCDF file.")
    parser.add_argument("--variable", type=str, required=True, help="Name of the variable inside the NetCDF file.")
    parser.add_argument("--n_modes", type=int, default=5, help="Number of EOF modes to retain (default: 5).")
    parser.add_argument("--apply_varimax", type=lambda x: (str(x).lower() == "true"), default=False,
                        help="Whether to apply Varimax rotation to the EOF loading matrix (default: False).")
    args = parser.parse_args()

    # -------------------------------------------------------------------
    # Load and prepare the data
    # -------------------------------------------------------------------
    X_raw, spatial_shape = load_netcdf(args.file, args.variable)
    X_centered, mean_vec = center_data(X_raw)

    # -------------------------------------------------------------------
    # Compute EOFs via scikit‑learn PCA (input shape: (time, space))
    # -------------------------------------------------------------------
    pca = PCA(n_components=args.n_modes)
    pcs = pca.fit_transform(X_centered)              # shape (time, n_modes)
    eofs = pca.components_                           # shape (n_modes, space)
    variance_fractions = pca.explained_variance_ratio_

    # -------------------------------------------------------------------
    # Optional Varimax rotation
    # -------------------------------------------------------------------
    if args.apply_varimax:
        # PCA loadings are already orthonormal; we rotate the loadings.
        rotated_loadings, rot_matrix = varimax(eofs.T)   # transpose => (space, modes)
        # Back‑transform PCs to keep the same physical meaning
        rotated_pcs = pcs @ rot_matrix
        eofs_to_plot = rotated_loadings.T
        pcs_to_plot = rotated_pcs
        rotation_note = " (Varimax rotated)"
    else:
        eofs_to_plot = eofs
        pcs_to_plot = pcs
        rotation_note = ""

    # -------------------------------------------------------------------
    # Reporting
    # -------------------------------------------------------------------
    print("\n=== EOF results ===")
    for i, frac in enumerate(variance_fractions, 1):
        print(f"Mode {i}{rotation_note}: explained variance = {frac:.2%}")

    # -------------------------------------------------------------------
    # Plot spatial patterns (original or rotated)
    # -------------------------------------------------------------------
    plot_spatial_patterns(eofs_to_plot, spatial_shape,
                          title=f"EOF Spatial Patterns{rotation_note}")

    # Plot the first few principal components time series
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
