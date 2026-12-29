import pytest
from decimal import Decimal

from harness.providers import Budget
from scripts import run_v04_simple_prompts as v04
from scripts.run_v03_grok import TASK_ORDER as V03_TASKS


def test_task_order_matches_v03_nine_tasks_with_ledger_sync_last():
    assert set(v04.TASK_ORDER) == set(V03_TASKS[:9])
    assert len(v04.TASK_ORDER) == 9
    assert v04.TASK_ORDER[-1] == "replicated-ledger-sync"
    assert v04.TASK_ORDER[0] == "ttl-lru-cache"


def test_dry_check_prompts_are_baseline_plus_one_line():
    checked = v04.dry_check_prompts()
    assert set(checked) == set(v04.ARMS)
    for arm, info in checked.items():
        assert info["r1_system_differs_only_by_added_line"] is True
        assert info["r2_system_is_baseline"] is True


def test_ledger_refuses_cap_above_15(tmp_path):
    with pytest.raises(SystemExit):
        v04.ledger(out_dir=tmp_path, cap_usd="15.01")


def test_run_phase_stops_cleanly_at_stop_spend(tmp_path):
    budget = Budget("15.00", tmp_path / "grok_budget.json")
    budget.calls.append({"cost_usd": "14.50", "model": v04.GROK47})
    budget.save()
    called = []
    events = v04.run_phase(
        ("ttl-lru-cache",),
        ("H_dont_make_mistakes",),
        budget,
        stop_spend="14.50",
        out_dir=tmp_path,
        client_factory=lambda: called.append(1),
    )
    assert called == []
    assert events and "phase spend stop" in events[0]["stopped"]
    assert budget.spent == Decimal("14.50")


def test_run_phase_stops_cleanly_when_halted(tmp_path):
    budget = Budget("15.00", tmp_path / "grok_budget.json")
    budget.halted = True
    budget.save()
    called = []
    events = v04.run_phase(
        ("ttl-lru-cache",),
        ("H_dont_make_mistakes",),
        budget,
        out_dir=tmp_path,
        client_factory=lambda: called.append(1),
    )
    assert called == []
    assert events and events[0]["stopped"] == "budget halted"
