"""Unit tests for the climate core engine (core.engine).

Run with any interpreter that has pytest available, e.g.::

    .venv\\Scripts\\python.exe -m pytest tests/test_core_engine.py -q

These tests pin the mathematical contracts of ClimateModeEngine:
    - sqrt(cos(lat)) physical weighting,
    - orthogonal Varimax rotation,
    - determinism of fit + projection,
    - recovery of a known dominant mode from a synthetic field,
    - NaN/land-sea mask handling,
    - de-weighting (physical units) on NetCDF export.
"""

import numpy as np
import pytest
import xarray as xr

from core.engine import ClimateModeEngine


# ---------------------------------------------------------------------------
# Synthetic fixture: two orthogonal latent modes + tiny noise
# ---------------------------------------------------------------------------
def _synthetic_da(n_time=60, n_lat=12, n_lon=18, seed=0):
    """Build a DataArray with a known dominant (mode-1) spatial signal.

    Mode 1 = meridional gradient (cos(lat)); Mode 2 = zonal wave (sin(lon)).
    Amplitude of mode 1 is twice mode 2, so EOF mode 1 must capture it.
    """
    rng = np.random.default_rng(seed)
    lat = np.linspace(-60, 60, n_lat)
    lon = np.linspace(0, 360, endpoint=False, num=n_lon)
    t = np.arange(n_time)

    m1 = (
        np.sin(2 * np.pi * t / 12)[:, None, None]
        * np.cos(np.deg2rad(lat))[None, :, None]
        * np.ones((1, 1, n_lon))
    )
    m2 = (
        np.cos(2 * np.pi * t / 12)[:, None, None]
        * np.sin(np.deg2rad(lon))[None, None, :]
        * np.ones((1, n_lat, 1))
    )
    data = 2.0 * m1 + 1.0 * m2 + 0.01 * rng.standard_normal((n_time, n_lat, n_lon))

    da = xr.DataArray(
        data.astype(np.float64),
        dims=("time", "lat", "lon"),
        coords={"time": t, "lat": lat, "lon": lon},
        name="temperature",
    )
    return da


# ---------------------------------------------------------------------------
# Physics: sqrt(cos(lat)) weighting
# ---------------------------------------------------------------------------
def test_lat_weights_equator_is_one():
    w = ClimateModeEngine._compute_lat_weights(np.array([0.0]))
    assert w[0] == pytest.approx(1.0)


def test_lat_weights_pole_is_zero():
    w = ClimateModeEngine._compute_lat_weights(np.array([90.0, -90.0]))
    assert w[0] == pytest.approx(0.0, abs=1e-9)
    assert w[1] == pytest.approx(0.0, abs=1e-9)


def test_lat_weights_midlatitude_value():
    # sqrt(cos(60 deg)) = sqrt(0.5)
    w = ClimateModeEngine._compute_lat_weights(np.array([60.0]))
    assert w[0] == pytest.approx(np.sqrt(0.5))


def test_lat_weights_rejects_nothing_on_flat_input():
    # Must not broadcast-fail on a 1-D array of arbitrary length
    w = ClimateModeEngine._compute_lat_weights(np.linspace(-90, 90, 7))
    assert w.shape == (7,)



# ---------------------------------------------------------------------------
# Varimax rotation: orthogonality
# ---------------------------------------------------------------------------
def test_varimax_rotation_is_orthogonal():
    rng = np.random.default_rng(1)
    loadings = rng.standard_normal((50, 4))
    _, R = ClimateModeEngine._varimax_rotation(loadings)
    product = R.T @ R  # R orthogonal => R.T @ R = I
    assert np.allclose(product, np.eye(R.shape[0]), atol=1e-8)


def test_varimax_preserves_total_variance():
    rng = np.random.default_rng(2)
    loadings = rng.standard_normal((60, 3))
    rotated, _ = ClimateModeEngine._varimax_rotation(loadings)
    assert np.linalg.norm(rotated) == pytest.approx(
        np.linalg.norm(loadings), rel=1e-8
    )


# ---------------------------------------------------------------------------
# Fit: shapes, determinism, variance
# ---------------------------------------------------------------------------
def test_fit_shapes():
    da = _synthetic_da()
    eng = ClimateModeEngine(n_modes=4, apply_varimax=True).fit(da)
    n_time, n_lat, n_lon = da.shape
    assert eng.eofs_.shape == (4, n_lat * n_lon)
    assert eng.pcs_.shape == (n_time, 4)
    assert eng.explained_variance_ratio_.shape == (4,)


def test_fit_is_deterministic():
    da = _synthetic_da()
    a = ClimateModeEngine(n_modes=4, apply_varimax=True).fit(da)
    b = ClimateModeEngine(n_modes=4, apply_varimax=True).fit(da)
    assert np.allclose(a.pcs_, b.pcs_)
    assert np.allclose(a.eofs_, b.eofs_)


def test_explained_variance_non_negative_and_bounded():
    da = _synthetic_da()
    eng = ClimateModeEngine(n_modes=4, apply_varimax=False).fit(da)
    ratios = eng.explained_variance_ratio_
    assert np.all(ratios >= 0)
    assert np.sum(ratios) <= 1.0 + 1e-9


# ---------------------------------------------------------------------------
# Projection: the O(N.k) operational path
# ---------------------------------------------------------------------------
def test_project_returns_n_modes_vector():
    da = _synthetic_da()
    eng = ClimateModeEngine(n_modes=4).fit(da)
    idx = eng.project_operational_run(da.isel(time=0).values)
    assert idx.shape == (4,)


def test_project_raises_before_fit():
    eng = ClimateModeEngine(n_modes=3)
    with pytest.raises(RuntimeError):
        eng.project_operational_run(np.zeros((12, 18)))


# ---------------------------------------------------------------------------
# Land/sea mask: NaN handling
# ---------------------------------------------------------------------------
def test_nan_mask_preserves_spatial_mapping():
    da = _synthetic_da(n_lat=12, n_lon=18).copy()
    # Inject a "sea" of NaN over a block of cells
    values = da.values.copy()
    values[:, 0:3, 0:4] = np.nan
    da.data = values

    eng = ClimateModeEngine(n_modes=3, apply_varimax=False).fit(da)
    n_valid = int(np.sum(eng.spatial_mask_))
    n_total = 12 * 18
    assert n_valid == n_total - 3 * 4  # 12 cells masked out
    # eofs only span the valid cells
    assert eng.eofs_.shape == (3, n_valid)


# ---------------------------------------------------------------------------
# Export: de-weighted physical units
# ---------------------------------------------------------------------------
def test_to_dataset_deweights_and_keeps_coords():
    da = _synthetic_da(n_lat=12, n_lon=18)
    eng = ClimateModeEngine(n_modes=3, apply_varimax=False).fit(da)
    ds = eng.to_dataset(da.to_dataset(name="temperature"))

    assert ds["eof_patterns"].dims == ("mode", "lat", "lon")
    assert ds["eof_patterns"].shape == (3, 12, 18)
    np.testing.assert_allclose(ds["lat"].values, da["lat"].values)
    np.testing.assert_allclose(ds["lon"].values, da["lon"].values)
    # No NaN on valid cells after de-weighting
    assert np.isfinite(ds["eof_patterns"].values).all()


def test_to_dataset_deweighting_inverts_sqrt_cos():
    # Pure-cos(lat) EOF must become ~flat after de-weighting (physically real).
    da = _synthetic_da(n_lat=12, n_lon=18)
    eng = ClimateModeEngine(n_modes=1, apply_varimax=False).fit(da)
    ds = eng.to_dataset(da.to_dataset(name="temperature"))
    pattern = ds["eof_patterns"].isel(mode=0).values
    # De-weighted pattern should vary far less across lat than the raw EOF,
    # because dividing by sqrt(cos(lat)) flattens the cos(lat) taper.
    # La taper cos(lat) est MÉRIDIENNE (le long de lat = axis 0) : c'est elle
    # que la dé-pondération par √cos(lat) aplatit. On mesure donc la dispersion
    # le long de lat (axis 0) — pas le long de lon (axis 1, dominé par le bruit).
    raw_row_std = np.nanstd(eng.eofs_[0].reshape(12, 18), axis=0).mean()
    dew_row_std = np.nanstd(pattern, axis=0).mean()
    assert dew_row_std < raw_row_std


def test_project_recovers_dominant_mode():
    da = _synthetic_da()
    eng = ClimateModeEngine(n_modes=4, apply_varimax=False).fit(da)
    lat = da["lat"].values
    lon = da["lon"].values
    pure_mode1 = np.cos(np.deg2rad(lat))[:, None] * np.ones((1, lon.size))
    idx = eng.project_operational_run(pure_mode1)
    assert np.argmax(np.abs(idx)) == 0
