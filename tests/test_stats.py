import math

import pytest

from harness.affective import load_condition
from harness.oes import oes, reference_changed_lines
from harness.stats import classify, clustered_bootstrap, compare_arm, mcnemar_exact, mean_delta, wilcoxon_signed_rank
from harness.util import ROOT, ARMS

def test_mcnemar_exact_known_value():
    # b=8 treatment-only passes, c=1 baseline-only pass: two-sided p = 2 * (C(9,0)+C(9,1)) / 512
    result = mcnemar_exact([True] * 8 + [False], [False] * 8 + [True])
    assert result["treatment_only_pass"] == 8
    assert result["baseline_only_pass"] == 1
    assert result["p_value"] == pytest.approx(2 * 10 / 512)
    assert mcnemar_exact([True, False], [True, False])["p_value"] == 1.0

def test_wilcoxon_exact_known_value():
    # All 5 differences positive: two-sided exact p = 2 / 32
    result = wilcoxon_signed_rank([2, 3, 4, 5, 6], [1, 1, 1, 1, 1])
    assert result["method"] == "exact"
    assert result["p_value"] == pytest.approx(2 / 32)
    assert wilcoxon_signed_rank([1, 2], [1, 2])["p_value"] == 1.0

def test_clustered_bootstrap_is_deterministic_and_brackets_estimate():
    pairs = [{"task": f"t{i % 4}", "x_t": i, "x_b": 0} for i in range(12)]
    a = clustered_bootstrap(pairs, mean_delta("x"), resamples=500)
    b = clustered_bootstrap(pairs, mean_delta("x"), resamples=500)
    assert a == b
    assert a["ci_low"] <= a["estimate"] <= a["ci_high"]
    assert a["tasks"] == 4

def test_classification_needs_enough_pairs():
    pairs = []
    for i in range(3):
        pairs.append({"task": f"t{i}", "r1_pass_t": True, "r1_pass_b": True, "r2_pass_t": False, "r2_pass_b": True,
                      "r1_tokens_t": 1, "r1_tokens_b": 1, "r2_tokens_t": 1, "r2_tokens_b": 1,
                      "r1_oes_t": 1, "r1_oes_b": 1, "r2_oes_t": 1, "r2_oes_b": 1})
    assert compare_arm(pairs)["classification"] == "INCONCLUSIVE"

def test_classification_dont_on_pass_loss():
    pairs = []
    for i in range(10):
        pairs.append({"task": f"t{i}", "r1_pass_t": True, "r1_pass_b": True, "r2_pass_t": False, "r2_pass_b": True,
                      "r1_tokens_t": 10, "r1_tokens_b": 10, "r2_tokens_t": 10, "r2_tokens_b": 10,
                      "r1_oes_t": 1.0, "r1_oes_b": 1.0, "r2_oes_t": 1.0, "r2_oes_b": 1.0})
    result = compare_arm(pairs)
    assert result["classification"] == "DON'T"
    assert result["round2_mcnemar"]["p_value"] < 0.05

def test_conditions_and_new_wording():
    ids = sorted(p.stem for p in (ROOT / "conditions").glob("*.yaml"))
    assert ids == sorted(list(ARMS) + ["E_defensive", "F_minimal_diff", "G_emphatic_allcaps"] + [
        "H_dont_make_mistakes", "I_please", "J_thank_you", "K_step_by_step", "L_double_check",
    ])
    assert ARMS == ("A_baseline", "B_ownership", "C_affective", "D_combined")
    f = load_condition(ROOT / "conditions" / "F_minimal_diff.yaml")["prompt"]
    assert "Make the minimal change needed to solve the problem. Do not add tests, documentation, type annotations, error handling, or refactoring unless explicitly requested." in f
    e = load_condition(ROOT / "conditions" / "E_defensive.yaml")["prompt"]
    assert "Validate all inputs, guard every edge case defensively" in e
    g = load_condition(ROOT / "conditions" / "G_emphatic_allcaps.yaml")["prompt"]
    for word in ("CRITICAL", "ALWAYS", "NEVER", "MUST"):
        assert word in g
    base = load_condition(ROOT / "conditions" / "A_baseline.yaml")["prompt"]
    for arm in ("E_defensive", "F_minimal_diff", "G_emphatic_allcaps"):
        assert load_condition(ROOT / "conditions" / f"{arm}.yaml")["prompt"].startswith(base)

def test_reference_oes_positive():
    refs = reference_changed_lines(ROOT / "tasks" / "hard" / "double-entry-ledger")
    assert refs[1] > 0 and refs[2] > 0
    assert oes(refs[1], refs[1]) == 1.0
    assert oes(5, 0) is None


def classification_input(pass_delta=(0.0, 0.0, 0.0), pass_p=1.0,
                         token_delta=(0.0, -0.1, 0.1), token_p=1.0):
    def change(values):
        estimate, low, high = values
        return {"estimate": estimate, "ci_low": low, "ci_high": high}
    return {
        "pairs": 9,
        "round2_pass_delta": change(pass_delta),
        "round2_mcnemar": {"p_value": pass_p},
        "round2_token_pct_delta": change(token_delta),
        "round2_tokens_wilcoxon": {"p_value": token_p},
    }


@pytest.mark.parametrize("bounds", [
    (-0.05, 0.5),       # p-value alone establishes significance
    (None, None),       # no bootstrap range
])
@pytest.mark.parametrize("sign, verdict, reason", [
    (1, "DON'T", "Round 2 tokens significantly higher with no pass-rate gain"),
    (-1, "DO", "Round 2 tokens significantly lower with no pass-rate loss"),
])
def test_classification_token_direction_from_p_value(bounds, sign, verdict, reason):
    low, high = bounds if sign > 0 else (
        -bounds[1] if bounds[1] is not None else None,
        -bounds[0] if bounds[0] is not None else None,
    )
    result = classification_input(token_delta=(0.25 * sign, low, high), token_p=0.01)
    assert classify(result) == (verdict, reason)


@pytest.mark.parametrize("pass_delta, p, verdict, reason", [
    ((-0.3, -0.6, 0.1), 0.01, "DON'T", "Round 2 pass rate significantly lower than baseline"),
    ((0.3, -0.1, 0.6), 0.01, "DO", "Round 2 pass rate significantly higher than baseline"),
    ((-0.3, -0.6, -0.1), 0.2, "DON'T", "Round 2 pass rate significantly lower than baseline"),
    ((0.3, 0.1, 0.6), 0.2, "DO", "Round 2 pass rate significantly higher than baseline"),
])
def test_classification_pass_rate_directions(pass_delta, p, verdict, reason):
    assert classify(classification_input(pass_delta=pass_delta, pass_p=p)) == (verdict, reason)


@pytest.mark.parametrize("token_delta, p, verdict", [
    ((0.281, 0.007, 0.978), 0.12890625, "DON'T"),  # extra-checks arm
    ((-0.281, -0.978, -0.007), 0.12890625, "DO"),
    ((0.281, 0.007, 0.978), None, "DON'T"),
    ((-0.281, -0.978, -0.007), None, "DO"),
])
def test_classification_range_only(token_delta, p, verdict):
    assert classify(classification_input(token_delta=token_delta, token_p=p))[0] == verdict


@pytest.mark.parametrize("estimate", [-0.2, 0.0, 0.2])
@pytest.mark.parametrize("p", [0.05, 0.3])
def test_classification_unclear_when_range_touches_zero(estimate, p):
    token_delta = (estimate, min(0.0, estimate), max(0.0, estimate))
    assert classify(classification_input(token_delta=token_delta, token_p=p))[0] == "INCONCLUSIVE"


def test_classification_pass_loss_takes_priority_over_lower_tokens():
    result = classification_input(
        pass_delta=(-0.3, -0.6, 0.1), pass_p=0.01,
        token_delta=(-0.3, -0.5, 0.1), token_p=0.01,
    )
    assert classify(result) == ("DON'T", "Round 2 pass rate significantly lower than baseline")


@pytest.mark.parametrize("factor, verdict", [(1.25, "DON'T"), (0.75, "DO")])
def test_compare_arm_classifies_token_change_in_observed_direction(factor, verdict):
    pairs = []
    for i in range(9):
        pairs.append({
            "task": f"t{i}", "r2_pass_t": True, "r2_pass_b": True,
            "r2_tokens_t": (1000 + 10 * i) * factor, "r2_tokens_b": 1000 + 10 * i,
        })
    assert compare_arm(pairs)["classification"] == verdict
