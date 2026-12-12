import math

from evaluation.metrics import bootstrap_ci, pair_outcomes, rank_avg, spearman, top1_hit


def test_rank_avg_handles_ties():
    assert list(rank_avg([10, 20, 20, 30])) == [1.0, 2.5, 2.5, 4.0]


def test_spearman_perfect_reversed_and_undefined():
    assert math.isclose(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
    assert math.isclose(spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
    assert math.isnan(spearman([1, 2, 3], [5, 5, 5]))     # constant scores: undefined


def test_pair_outcomes():
    human = [1, 2, 3]                       # lower rank is better
    assert pair_outcomes(human, [90, 60, 30]) == [1.0, 1.0, 1.0]
    assert pair_outcomes(human, [30, 60, 90]) == [0.0, 0.0, 0.0]
    assert pair_outcomes(human, [50, 50, 50]) == [0.5, 0.5, 0.5]
    assert pair_outcomes([1, 1, 2], [9, 8, 7]) == [1.0, 1.0]   # human tie is skipped


def test_top1_hit():
    assert top1_hit([1, 2, 3], [90, 60, 30]) == 1.0
    assert top1_hit([1, 2, 3], [30, 60, 90]) == 0.0
    assert top1_hit([1, 1, 3], [90, 90, 10]) == 1.0           # tied top, both human-first
    assert top1_hit([1, 2, 3], [90, 90, 10]) == 0.5           # tied top, half correct


def test_bootstrap_ci_brackets_the_mean():
    lo, hi = bootstrap_ci([1.0] * 8 + [0.0] * 2)
    assert lo <= 0.8 <= hi and 0 <= lo and hi <= 1
    assert all(math.isnan(x) for x in bootstrap_ci([]))
