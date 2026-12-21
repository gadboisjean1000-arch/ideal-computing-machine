"""Regression tests for plus_core robustness layer.

These tests pin the "mean is visible, sigma decides in silence" behaviour: a
path with lower mean but higher sigma can be rejected in favour of a path
with slightly higher mean but lower sigma when robust_factor > 0.
"""
import pytest

from plus_core import PlusCore, plus_cost_robust

# ---------------------------------------------------------------------------
# plus_cost_robust
# ---------------------------------------------------------------------------
class TestPlusCostRobust:
    def test_mean_is_visible_and_zero_spread(self):
        path = {"time": 2.0, "tokens": 4.0, "risk": 6.0, "complexity": 8.0}
        assert plus_cost_robust(path, k=0.0) == 5.0  # mean
        assert plus_cost_robust(path, k=1.0) == pytest.approx(5.0 + (2.23606797749979))

    def test_sigma_penalty_changes_mean(self):
        # [10, 20, 30, 40] -> mean 25, sigma ~11.18
        path = {"time": 10.0, "tokens": 20.0, "risk": 30.0, "complexity": 40.0}
        with_sigma = plus_cost_robust(path, k=1.0)
        assert with_sigma > (10 + 20 + 30 + 40) / 4.0  # penalty applied

    def test_equal_values_no_sigma(self):
        path = {"time": 5.0, "tokens": 5.0, "risk": 5.0, "complexity": 5.0}
        # sigma = 0 -> robust_cost == mean regardless of k
        assert plus_cost_robust(path, k=100.0) == 5.0

    def test_dict_paths_accepted(self):
        path = {"time": 1.0, "tokens": 2.0, "risk": 3.0, "complexity": 4.0}
        assert plus_cost_robust(path, k=0.0) == pytest.approx(2.5)


# ---------------------------------------------------------------------------
# robust_factor > 0  -> sigma decides the best path (silently)
# ---------------------------------------------------------------------------
class TestRobustFactorSilence:
    def test_lower_mean_higher_sigma_rejected(self):
        """Path A: lower mean, higher sigma  -> rejected when robust_factor > 0."""
        path_a = {"time": 1.0, "tokens": 1.0, "risk": 1.0, "complexity": 3.0}
        path_b = {"time": 2.0, "tokens": 2.0, "risk": 2.0, "complexity": 2.0}

        # Path A: mean 1.5, sigma ~0.87  (lower mean, but spread)
        # Path B: mean 2.0, sigma 0      (higher mean, but flat)
        assert plus_cost_robust(path_a, k=0.0) < plus_cost_robust(path_b, k=0.0)

        # Without robust, path A wins (lower mean, higher sigma)
        core_flat = PlusCore(robust_factor=0.0)
        assert core_flat.evaluate_paths([path_a])[0][1] < core_flat.evaluate_paths([path_b])[0][1]

        # With robust (k=1.0), path B wins because its path is flat (sigma=0)
        core_robust = PlusCore(robust_factor=1.0)
        scored = core_robust.evaluate_paths([path_a, path_b])
        assert scored[0][0]["robust_cost"] > scored[1][0]["robust_cost"]  # A > B

    def test_paths_have_robust_attributes(self):
        path = {"time": 1.0, "tokens": 1.0, "risk": 1.0, "complexity": 1.0}
        scored = PlusCore(robust_factor=1.0).evaluate_paths([path])
        assert scored[0][0]["robust_cost"] == 1.0
        assert scored[0][0]["_mean"] == 1.0
        assert scored[0][0]["_std"] == 0.0
