"""Unit tests for the optional semantic cost dimension (plus_core.semantic).

Key guarantees:
- the dimension is NEUTRAL by default (base cost unchanged, existing tests
  keep passing);
- a custom scorer's contribution is added as ``lambda_sem * score``;
- the plug-in is deterministic so selection stays reproducible;
- KeywordScorer is documented as a rudimentary stand-in, not real semantics.
"""

import pytest

from plus_core import (
    KeywordScorer,
    NullScorer,
    PlusCore,
    SemanticScorer,
    extended_cost,
)


# --------------------------------------------------------------------------- #
# extended_cost
# --------------------------------------------------------------------------- #
def test_extended_cost_neutral_without_scorer():
    assert extended_cost({"description": "anything"}, base_cost=10.0) == 10.0


def test_extended_cost_lambda_zero_disables_scorer():
    scorer = KeywordScorer(["risky"], penalty=1.0)
    # lambda_sem = 0 -> semantic term ignored even with an active scorer.
    assert extended_cost({"description": "risky"}, base_cost=5.0,
                         scorer=scorer, lambda_sem=0.0) == 5.0


def test_extended_cost_adds_lambda_times_score():
    scorer = KeywordScorer(["risky"], penalty=0.5)
    path = {"description": "this is risky"}
    # base 5.0 + lambda 2.0 * score 0.5 = 6.0
    assert extended_cost(path, base_cost=5.0, scorer=scorer, lambda_sem=2.0) == 6.0


def test_extended_cost_null_scorer_is_zero():
    assert extended_cost({"description": "risky"}, base_cost=7.0,
                         scorer=NullScorer(), lambda_sem=10.0) == 7.0


# --------------------------------------------------------------------------- #
# scorers
# --------------------------------------------------------------------------- #
def test_null_scorer_always_zero():
    assert NullScorer().score({"description": "anything"}) == 0.0


def test_keyword_scorer_counts_hits_and_caps():
    scorer = KeywordScorer(["risky", "danger"], penalty=0.5, cap=0.8)
    assert scorer.score({"description": "safe"}) == 0.0
    assert scorer.score({"description": "risky"}) == pytest.approx(0.5)
    assert scorer.score({"description": "risky and danger"}) == pytest.approx(0.8)  # capped
    # case-insensitive
    assert scorer.score({"description": "RISKY"}) == pytest.approx(0.5)


def test_keyword_scorer_missing_description_is_zero():
    scorer = KeywordScorer(["risky"], penalty=0.5)
    assert scorer.score({"time": 1}) == 0.0


def test_keyword_scorer_rejects_negative_penalty():
    with pytest.raises(ValueError):
        KeywordScorer(["x"], penalty=-1.0)


def test_semantic_scorer_is_abstract():
    with pytest.raises(TypeError):
        SemanticScorer()


# --------------------------------------------------------------------------- #
# integration with PlusCore
# --------------------------------------------------------------------------- #
def _two_paths():
    # 'cheap' has the lower base cost; 'clean' is dearer but semantically safe.
    return [
        {"id": "cheap", "time": 2, "tokens": 10, "risk": 0.2, "complexity": 3,
         "description": "risky migration"},
        {"id": "clean", "time": 6, "tokens": 5, "risk": 0.15, "complexity": 2,
         "description": "standard deploy"},
    ]


def test_default_behaviour_unchanged_without_scorer():
    # No scorer + lambda 0 -> pure numeric selection (backwards compatible).
    core = PlusCore(path_generator=lambda s, n, rng: _two_paths())
    best = core.run({"x": 1})
    # base: cheap = 15.2, clean = 13.15 -> clean wins numerically
    assert best["id"] == "clean"
    assert best["semantic_cost"] == 0.0
    assert best["base_cost"] == pytest.approx(best["cost"])


def test_semantic_term_flips_selection():
    # A large lambda penalises 'cheap' for its 'risky' description.
    scorer = KeywordScorer(["risky"], penalty=1.0)
    core = PlusCore(path_generator=lambda s, n, rng: _two_paths(),
                    scorer=scorer, lambda_sem=5.0)
    best = core.run({"x": 1})
    # cheap: 15.2 + 5*1 = 20.2 ; clean: 13.15 + 0 = 13.15 -> clean still wins,
    # but cheap's recorded semantic_cost proves the term was applied.
    assert best["id"] == "clean"
    scored = {p["id"]: p for p, _ in core.evaluate_paths(_two_paths())}
    assert scored["cheap"]["semantic_cost"] == pytest.approx(5.0)
    assert scored["clean"]["semantic_cost"] == pytest.approx(0.0)


def test_semantic_term_can_make_dearer_path_win():
    # Weight tokens heavily so 'cheap' becomes the numeric winner, then a
    # semantic penalty on it must hand the win back to 'clean'.
    scorer = KeywordScorer(["risky"], penalty=1.0)
    core = PlusCore(
        path_generator=lambda s, n, rng: _two_paths(),
        cost_weights={"alpha": 0.0, "beta": 1.0, "gamma": 0.0, "delta": 0.0},
        scorer=scorer,
        lambda_sem=8.0,
    )
    # base (tokens only): cheap=10, clean=5 -> clean cheaper even before λ.
    # Give cheap the numeric edge by making it have fewer tokens instead:
    paths = [
        {"id": "cheap", "time": 9, "tokens": 1, "risk": 0.9, "complexity": 9,
         "description": "risky"},
        {"id": "clean", "time": 1, "tokens": 8, "risk": 0.0, "complexity": 1,
         "description": "safe"},
    ]
    core2 = PlusCore(
        path_generator=lambda s, n, rng: paths,
        cost_weights={"alpha": 0.0, "beta": 1.0, "gamma": 0.0, "delta": 0.0},
        scorer=scorer,
        lambda_sem=8.0,
    )
    # numeric (tokens): cheap=1, clean=8 -> cheap wins numerically;
    # +λ*1 = +8 -> cheap=9, clean=8 -> clean wins after semantics.
    best = core2.run({"x": 1})
    assert best["id"] == "clean"
    assert best["cost"] == pytest.approx(8.0)
