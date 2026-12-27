from harness.affective import AffectiveState, load_condition, make_controller, error_hash
from harness.util import ROOT, ARMS

def test_initial_and_normal_transitions():
    a = AffectiveState()
    assert a.state.mode == "explore"
    a.observe({"tool": "read_file", "ok": True})
    assert a.state.mode == "implement"
    a.observe({"tool": "patch_file", "ok": True, "changed": True})
    assert a.state.mode == "verify"
    a.observe({"tool": "run_tests", "ok": True})
    assert a.state.mode == "verify"
    assert a.state.confidence > 0.5

def test_repeated_failures_trigger_recovery():
    a = AffectiveState()
    failure = {"tool": "run_tests", "ok": False, "error": "FAILED test_x"}
    a.observe(failure)
    assert a.state.mode != "step_back_root_cause"
    a.observe(failure)
    assert a.state.mode == "step_back_root_cause"
    assert a.state.repeated_errors == 2
    assert "Stop repeating" in a.instruction()
    a.observe({"tool": "read_file", "ok": True})
    assert a.state.mode == "step_back_root_cause"
    a.observe({"tool": "list_files", "ok": True})
    assert a.state.mode == "implement"
    a.observe({"tool": "run_tests", "ok": True})
    assert a.state.mode == "verify"
    assert a.state.consecutive_failures == 0

def test_zero_diff_retries():
    a = AffectiveState()
    for _ in range(2):
        a.observe({"tool": "write_file", "ok": True, "changed": False})
    assert a.state.mode == "step_back_root_cause"
    assert a.state.zero_diff_retries == 2

def test_distinct_failures_and_bounds():
    a = AffectiveState()
    for i in range(10):
        a.observe({"tool": "run_tests", "ok": False, "error": str(i) + " different"})
    s = a.snapshot()
    assert s["mode"] == "step_back_root_cause"
    assert 0 <= s["frustration"] <= 1
    assert 0 <= s["confidence"] <= 1
    assert 0 <= s["curiosity"] <= 1

def test_deterministic_sequence():
    events = [
        {"tool": "run_tests", "ok": False, "error": "error"},
        {"tool": "patch_file", "ok": False},
        {"tool": "read_file", "ok": True},
    ]
    a, b = AffectiveState(), AffectiveState()
    assert [a.observe(e) for e in events] == [b.observe(e) for e in events]
    assert error_hash("failed in 0.12s") == error_hash("failed in 0.34s")

def test_factorial_conditions():
    conditions = [load_condition(ROOT / "conditions" / f"{arm}.yaml") for arm in ARMS]
    assert [(c["ownership"], c["affective"]["enabled"]) for c in conditions] == [
        (False, False), (True, False), (False, True), (True, True)
    ]
    assert conditions[0]["prompt"] == conditions[2]["prompt"]
    assert conditions[1]["prompt"] == conditions[3]["prompt"]
    assert conditions[1]["prompt"].startswith(conditions[0]["prompt"])
    assert [make_controller(c) is not None for c in conditions] == [False, False, True, True]
