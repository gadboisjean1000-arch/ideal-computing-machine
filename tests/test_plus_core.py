"""Unit tests for the PLUS core module (plus_core).

Run with either interpreter that has pytest available, e.g.::

    C:\\Espressif\\tools\\python\\python.exe -m pytest tests/test_plus_core.py -q

These tests pin the behaviour that was fixed relative to the original draft:
the dict-law crash, the missing cost attachment, the non-deterministic
generator and the missing audit trail.
"""

import pytest

from plus_core import MinimalCostLaw, PlusCore, plus_cost
from plus_core.core import NoCompliantPathError
from plus_core.law import PlusLaw


# --------------------------------------------------------------------------- #
# cost.py
# --------------------------------------------------------------------------- #
def test_plus_cost_weighted_sum():
    path = {"time": 2.0, "tokens": 10, "risk": 0.5, "complexity": 4}
    expected = 1.0 * 2.0 + 1.0 * 10 + 1.0 * 0.5 + 1.0 * 4
    assert plus_cost(path) == pytest.approx(expected)


def test_plus_cost_custom_weights():
    path = {"time": 1.0, "tokens": 1.0, "risk": 1.0, "complexity": 1.0}
    assert plus_cost(path, alpha=2, beta=3, gamma=4, delta=5) == pytest.approx(14)


def test_plus_cost_missing_fields_default_zero():
    assert plus_cost({}) == 0.0


def test_plus_cost_accepts_object_attributes():
    class P:
        time = 1.0
        tokens = 2.0
        risk = 0.0
        complexity = 3.0

    assert plus_cost(P()) == pytest.approx(6.0)


def test_plus_cost_ignores_non_numeric():
    path = {"time": "not-a-number", "tokens": 5}
    assert plus_cost(path) == pytest.approx(5)


# --------------------------------------------------------------------------- #
# law.py
# --------------------------------------------------------------------------- #
def test_minimal_cost_law_accepts_finite_cost_dict():
    assert MinimalCostLaw().evaluate({"cost": 12.5}) is True


def test_minimal_cost_law_rejects_missing_cost():
    assert MinimalCostLaw().evaluate({"id": "p0"}) is False


def test_minimal_cost_law_ceiling():
    law = MinimalCostLaw(max_cost=10.0)
    assert law.evaluate({"cost": 9.99}) is True
    assert law.evaluate({"cost": 10.0}) is True  # inclusive
    assert law.evaluate({"cost": 10.001}) is False


def test_plus_law_is_abstract():
    with pytest.raises(TypeError):
        PlusLaw()  # cannot instantiate abstract class


def test_custom_law_example():
    class LowRiskLaw(PlusLaw):
        def evaluate(self, state):
            return state.get("risk", 1.0) < 0.5

    law = LowRiskLaw()
    assert law.evaluate({"risk": 0.2}) is True
    assert law.evaluate({"risk": 0.8}) is False


# --------------------------------------------------------------------------- #
# core.py — the regression tests
# --------------------------------------------------------------------------- #
def test_run_does_not_crash_on_default_law():
    # The original MinimalCostLaw raised AttributeError here.
    core = PlusCore(seed=1)
    best = core.run({"description": "demo"})
    assert isinstance(best, dict)
    assert "cost" in best  # cost is attached before selection


def test_run_is_deterministic_with_same_seed():
    a = PlusCore(seed=123).run({"x": 1})
    b = PlusCore(seed=123).run({"x": 1})
    assert a == b


def test_run_differs_with_different_seed():
    a = PlusCore(seed=1).run({"x": 1})
    b = PlusCore(seed=2).run({"x": 1})
    assert a != b


def test_selected_path_is_minimal_cost():
    def generator(state, num, rng):
        # Fixed, rng-independent paths so the expectation is exact.
        return [
            {"id": "p0", "time": 5.0, "tokens": 10, "risk": 0.5, "complexity": 8},
            {"id": "p1", "time": 1.0, "tokens": 2, "risk": 0.1, "complexity": 1},
            {"id": "p2", "time": 3.0, "tokens": 5, "risk": 0.2, "complexity": 3},
        ]

    core = PlusCore(seed=99, path_generator=generator)
    best = core.run({"x": 1})
    # p1 cost = 1.0 + 2 + 0.1 + 1 = 4.1 (the minimum of the three).
    assert best["id"] == "p1"
    assert best["cost"] == pytest.approx(4.1)


def test_history_recorded_without_dispatch():
    core = PlusCore(seed=5)
    core.run({"x": 1})
    core.run({"x": 1})
    assert len(core.history) == 2


def test_dispatch_routes_to_agents():
    calls = []

    def coder(step):
        calls.append(("coder", step))

    def searcher(step):
        calls.append(("searcher", step))

    agents = {"coder": coder, "searcher": searcher}

    def generator(state, num, rng):
        return [
            {
                "id": "p0",
                "time": 1.0,
                "tokens": 1,
                "risk": 0.0,
                "complexity": 1,
                "steps": [{"agent": "coder"}, {"agent": "searcher"}],
            }
        ]

    core = PlusCore(seed=0, path_generator=generator)
    best = core.run({"x": 1}, agents=agents, dispatch=True)
    assert best["id"] == "p0"
    assert [name for name, _ in calls] == ["coder", "searcher"]


def test_dispatch_ignores_unknown_agent():
    called = []

    def known(step):
        called.append(step)

    agents = {"known": known}

    def generator(state, num, rng):
        return [
            {
                "id": "p0",
                "time": 1.0,
                "tokens": 1,
                "risk": 0.0,
                "complexity": 1,
                "steps": [{"agent": "known"}, {"agent": "ghost"}],
            }
        ]

    core = PlusCore(path_generator=generator)
    core.run({"x": 1}, agents=agents, dispatch=True)
    assert len(called) == 1  # ghost skipped, no crash


def test_no_compliant_path_raises():
    law = MinimalCostLaw(max_cost=0.0)  # impossible for positive costs

    def generator(state, num, rng):
        return [
            {"id": f"p{i}", "time": 5.0, "tokens": 50, "risk": 0.5, "complexity": 5}
            for i in range(num)
        ]

    core = PlusCore(laws=[law], path_generator=generator)
    with pytest.raises(NoCompliantPathError):
        core.run({"x": 1})


def test_empty_candidate_set_raises():
    core = PlusCore(path_generator=lambda state, num, rng: [])
    with pytest.raises(NoCompliantPathError):
        core.run({"x": 1})


def test_input_paths_not_mutated():
    original = {"id": "p0", "time": 1.0, "tokens": 1, "risk": 0.0, "complexity": 1}
    core = PlusCore()
    scored = core.evaluate_paths([original])
    # evaluate_paths returns copies with cost; the original stays untouched.
    assert "cost" not in original
    # cost = alpha*1 + beta*1 + gamma*0 + delta*1 = 3.0
    assert scored[0][0]["cost"] == pytest.approx(3.0)

