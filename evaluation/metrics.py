"""Ranking-agreement metrics (pure numpy, no project imports)."""
import numpy as np


def rank_avg(values):
    """1-based ranks, ties share the average rank."""
    values = np.asarray(values, dtype=float)
    order = np.argsort(values, kind="mergesort")
    sorted_vals = values[order]
    ranks = np.empty(len(values))
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and sorted_vals[j + 1] == sorted_vals[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(a, b):
    """Spearman correlation. NaN when either side is constant (undefined)."""
    ra, rb = rank_avg(a), rank_avg(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def pair_outcomes(human_rank, scores):
    """For every pair the human ordered (lower rank = better): 1 if the app agrees,
    0.5 if the app ties them, 0 if it disagrees. Human ties are skipped."""
    out = []
    n = len(scores)
    for i in range(n):
        for j in range(i + 1, n):
            if human_rank[i] == human_rank[j]:
                continue
            better, worse = (i, j) if human_rank[i] < human_rank[j] else (j, i)
            diff = scores[better] - scores[worse]
            out.append(1.0 if diff > 0 else 0.5 if diff == 0 else 0.0)
    return out


def top1_hit(human_rank, scores):
    """Share of the app's top pick(s) that the human also ranked first (handles ties)."""
    best = max(scores)
    top = [i for i, s in enumerate(scores) if s == best]
    human_best = min(human_rank)
    return sum(1 for i in top if human_rank[i] == human_best) / len(top)


def bootstrap_ci(values, n_boot=2000, seed=0, alpha=0.05):
    """Approximate 95% interval for a mean (pairs within a job are not fully independent)."""
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = rng.choice(v, size=(n_boot, len(v)), replace=True).mean(axis=1)
    return float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))