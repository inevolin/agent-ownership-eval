"""Paired statistics for v0.3: task-clustered bootstrap, exact McNemar, Wilcoxon signed-rank.

Dependency-light: standard library plus numpy (already installed for matplotlib).
"""
import math
import random
from collections import defaultdict

import numpy as np

BOOTSTRAP_RESAMPLES = 5000
BOOTSTRAP_SEED = 20261227
ALPHA = 0.05
MIN_PAIRS = 5


def _percentile(sorted_values, q):
    if not sorted_values:
        return None
    pos = (len(sorted_values) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] * (hi - pos) + sorted_values[hi] * (pos - lo)


def clustered_bootstrap(pairs, statistic, resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED):
    """pairs: list of dicts with key 'task'. Resample tasks with replacement."""
    by_task = defaultdict(list)
    for p in pairs:
        by_task[p["task"]].append(p)
    tasks = sorted(by_task)
    point = statistic(pairs)
    if point is None or len(tasks) < 2:
        return {"estimate": point, "ci_low": None, "ci_high": None, "tasks": len(tasks), "pairs": len(pairs)}
    rng = random.Random(seed)
    values = []
    for _ in range(resamples):
        sample = []
        for _ in tasks:
            sample.extend(by_task[rng.choice(tasks)])
        value = statistic(sample)
        if value is not None:
            values.append(value)
    values.sort()
    return {
        "estimate": point,
        "ci_low": _percentile(values, 0.025),
        "ci_high": _percentile(values, 0.975),
        "tasks": len(tasks),
        "pairs": len(pairs),
    }


def mean_delta(field):
    def stat(pairs):
        vals = [p[field + "_t"] - p[field + "_b"] for p in pairs
                if p.get(field + "_t") is not None and p.get(field + "_b") is not None]
        return sum(vals) / len(vals) if vals else None
    return stat


def percent_delta(field):
    """Ratio of sums: (sum treatment - sum baseline) / sum baseline."""
    def stat(pairs):
        vals = [(p[field + "_t"], p[field + "_b"]) for p in pairs
                if p.get(field + "_t") is not None and p.get(field + "_b") is not None]
        base = sum(b for _, b in vals)
        if not vals or base == 0:
            return None
        return (sum(t for t, _ in vals) - base) / base
    return stat


def mcnemar_exact(treatment, baseline):
    """Two-sided exact McNemar test. Inputs are paired booleans (pass=True)."""
    b = sum(1 for t, a in zip(treatment, baseline) if t and not a)  # treatment wins
    c = sum(1 for t, a in zip(treatment, baseline) if a and not t)  # baseline wins
    n = b + c
    if n == 0:
        return {"treatment_only_pass": b, "baseline_only_pass": c, "p_value": 1.0}
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return {"treatment_only_pass": b, "baseline_only_pass": c, "p_value": min(1.0, 2 * tail)}


def _rank_abs(values):
    order = sorted(range(len(values)), key=lambda i: abs(values[i]))
    ranks = [0.0] * len(values)
    i = 0
    tie_correction = 0.0
    while i < len(order):
        j = i
        while j + 1 < len(order) and abs(values[order[j + 1]]) == abs(values[order[i]]):
            j += 1
        avg = (i + j + 2) / 2
        t = j - i + 1
        tie_correction += t ** 3 - t
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks, tie_correction


def wilcoxon_signed_rank(treatment, baseline):
    """Two-sided Wilcoxon signed-rank test on treatment - baseline.

    Exact null distribution when n <= 20 and there are no ties; otherwise the
    normal approximation with continuity correction and tie correction.
    Zero differences are dropped.
    """
    diffs = [t - b for t, b in zip(treatment, baseline) if t is not None and b is not None and t != b]
    n = len(diffs)
    if n == 0:
        return {"n": 0, "w_plus": 0.0, "p_value": 1.0, "method": "no nonzero differences"}
    ranks, tie_correction = _rank_abs(diffs)
    w_plus = sum(r for r, d in zip(ranks, diffs) if d > 0)
    total = n * (n + 1) / 2
    if n <= 20 and tie_correction == 0:
        counts = {0: 1}
        for r in range(1, n + 1):
            new = defaultdict(int)
            for s, c in counts.items():
                new[s] += c
                new[s + r] += c
            counts = new
        observed = int(round(w_plus))
        dist = min(observed, total - observed)
        tail = sum(c for s, c in counts.items() if s <= dist + 1e-9)
        p = min(1.0, 2 * tail / 2 ** n)
        method = "exact"
    else:
        mean = total / 2
        var = n * (n + 1) * (2 * n + 1) / 24 - tie_correction / 48
        if var <= 0:
            return {"n": n, "w_plus": w_plus, "p_value": 1.0, "method": "degenerate"}
        z = (abs(w_plus - mean) - 0.5) / math.sqrt(var)
        p = math.erfc(max(z, 0) / math.sqrt(2))
        method = "normal approximation with continuity correction"
    return {"n": n, "w_plus": w_plus, "p_value": min(1.0, p), "method": method}


def _significant_direction(ci, p, direction):
    """Direction follows the observed change; either test can establish significance."""
    significant = (
        (p is not None and p < ALPHA)
        or (ci["ci_low"] is not None and ci["ci_low"] > 0)
        or (ci["ci_high"] is not None and ci["ci_high"] < 0)
    )
    estimate = ci.get("estimate")
    if not significant or estimate is None:
        return False
    return estimate > 0 if direction > 0 else estimate < 0


def classify(result):
    """DO / DON'T / INCONCLUSIVE for one treatment versus A_baseline on one model.

    DON'T: Round 2 pass rate significantly lower.
    DO: Round 2 pass rate significantly higher, or Round 2 tokens significantly lower
        without a significantly lower Round 2 pass rate.
    Otherwise INCONCLUSIVE. Fewer than MIN_PAIRS pairs is always INCONCLUSIVE.

    The direction is the sign of the observed change (the bootstrap point estimate).
    A change is significant when its two-sided p-value is below ALPHA or its 95%
    bootstrap range stays entirely on one side of 0.
    """
    if result["pairs"] < MIN_PAIRS:
        return "INCONCLUSIVE", f"only {result['pairs']} paired runs"
    r2 = result["round2_pass_delta"]
    tok = result["round2_token_pct_delta"]
    pass_worse = _significant_direction(r2, result["round2_mcnemar"]["p_value"], -1)
    pass_better = _significant_direction(r2, result["round2_mcnemar"]["p_value"], 1)
    tok_lower = _significant_direction(tok, result["round2_tokens_wilcoxon"]["p_value"], -1)
    tok_higher = _significant_direction(tok, result["round2_tokens_wilcoxon"]["p_value"], 1)
    if pass_worse:
        return "DON'T", "Round 2 pass rate significantly lower than baseline"
    if pass_better:
        return "DO", "Round 2 pass rate significantly higher than baseline"
    if tok_lower:
        return "DO", "Round 2 tokens significantly lower with no pass-rate loss"
    if tok_higher:
        return "DON'T", "Round 2 tokens significantly higher with no pass-rate gain"
    return "INCONCLUSIVE", "no statistically significant difference"


def compare_arm(pairs):
    """pairs: dicts with task, and <metric>_t / <metric>_b fields."""
    out = {"pairs": len(pairs), "tasks": len({p["task"] for p in pairs})}
    for field in ("r1_pass", "r2_pass"):
        out[{"r1_pass": "round1_pass_delta", "r2_pass": "round2_pass_delta"}[field]] = clustered_bootstrap(pairs, mean_delta(field))
    for field in ("r1_tokens", "r2_tokens"):
        out[{"r1_tokens": "round1_token_pct_delta", "r2_tokens": "round2_token_pct_delta"}[field]] = clustered_bootstrap(pairs, percent_delta(field))
    for field in ("r1_oes", "r2_oes"):
        out[{"r1_oes": "round1_oes_delta", "r2_oes": "round2_oes_delta"}[field]] = clustered_bootstrap(pairs, mean_delta(field))
    for field, key in (("r1_pass", "round1_mcnemar"), ("r2_pass", "round2_mcnemar")):
        sel = [p for p in pairs if p.get(field + "_t") is not None and p.get(field + "_b") is not None]
        out[key] = mcnemar_exact([bool(p[field + "_t"]) for p in sel], [bool(p[field + "_b"]) for p in sel])
    for field, key in (("r1_tokens", "round1_tokens_wilcoxon"), ("r2_tokens", "round2_tokens_wilcoxon"),
                       ("r1_oes", "round1_oes_wilcoxon"), ("r2_oes", "round2_oes_wilcoxon")):
        out[key] = wilcoxon_signed_rank([p.get(field + "_t") for p in pairs], [p.get(field + "_b") for p in pairs])
    label, reason = classify(out)
    out["classification"] = label
    out["classification_reason"] = reason
    return out
