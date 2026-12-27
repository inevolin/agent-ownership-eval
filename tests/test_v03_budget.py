import importlib.util
from datetime import datetime, timezone

import pytest

from harness.providers import BudgetExceeded
from harness.util import ROOT
from harness.v03_budget import DailyTokenLedger, DailyTokenLimit, pool_for

def test_pool_assignment_refuses_paid_models():
    assert pool_for("openai/gpt-5.4-nano") == "mini_nano"
    assert pool_for("openai/gpt-5.4-mini") == "mini_nano"
    assert pool_for("openai/gpt-5.4") == "standard"
    with pytest.raises(ValueError):
        pool_for("openai/gpt-6.3-astra")
    with pytest.raises(ValueError):
        pool_for("gemini/gemini-4-hydrogen")

def test_hard_stop_blocks_before_call(tmp_path):
    ledger = DailyTokenLedger(tmp_path / "ledger.json")
    r = ledger.reserve("openai/gpt-5.4", 140_000)
    with pytest.raises(DailyTokenLimit):
        ledger.reserve("openai/gpt-5.4", 10_001)
    ledger.settle(r, 100_000, 20_000)
    assert ledger.remaining("openai/gpt-5.4") == 30_000
    # Shared pool: another standard model sees the same usage.
    assert ledger.remaining("openai/gpt-5.2") == 30_000
    ledger.reserve("openai/gpt-5.4-mini", 1_500_000)
    with pytest.raises(DailyTokenLimit):
        ledger.reserve("openai/gpt-5.4-nano", 1)
    assert issubclass(DailyTokenLimit, BudgetExceeded)

def test_cached_tokens_are_not_subtracted(tmp_path):
    ledger = DailyTokenLedger(tmp_path / "ledger.json")
    r = ledger.reserve("openai/gpt-5.4-mini", 10_000)
    assert ledger.settle(r, 8_000, 1_000) == 9_000

def test_utc_day_reset_and_persistence(tmp_path):
    now = [datetime(2026, 12, 27, 23, 0, tzinfo=timezone.utc)]
    path = tmp_path / "ledger.json"
    ledger = DailyTokenLedger(path, clock=lambda: now[0])
    r = ledger.reserve("openai/gpt-5.4-nano", 1_500_000)
    ledger.settle(r, 1_500_000, 0)
    again = DailyTokenLedger(path, clock=lambda: now[0])
    assert again.remaining("openai/gpt-5.4-nano") == 0
    now[0] = datetime(2026, 12, 28, 0, 1, tzinfo=timezone.utc)
    assert again.remaining("openai/gpt-5.4-nano") == 1_500_000

def test_model_cap_split(tmp_path):
    ledger = DailyTokenLedger(tmp_path / "ledger.json")
    r = ledger.reserve("openai/gpt-5.4-nano", 700_000, model_cap=750_000)
    ledger.settle(r, 700_000, 0)
    with pytest.raises(DailyTokenLimit):
        ledger.reserve("openai/gpt-5.4-nano", 50_001, model_cap=750_000)
    ledger.reserve("openai/gpt-5.4-mini", 750_000, model_cap=750_000)

def test_stale_reservation_counted(tmp_path):
    ledger = DailyTokenLedger(tmp_path / "ledger.json")
    ledger.reserve("openai/gpt-5.4", 5_000)
    assert ledger.recover_stale_reservations() == 5_000
    assert ledger.remaining("openai/gpt-5.4") == 145_000

def load_runner():
    spec = importlib.util.spec_from_file_location("run_v03", ROOT / "scripts" / "run_v03.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_schedule_trials_and_balance():
    runner = load_runner()
    cells = list(runner.schedule())
    assert len(cells) == 3 * 12 * 7
    assert runner.TRIALS == 3
    first_trial = [c for c in cells if c[0] == 1]
    assert len(first_trial) == 84
    assert first_trial[0] == (1, "double-entry-ledger", "A_baseline")
    assert {c[2] for c in first_trial[:7]} == set(runner.ARMS_V03)
    assert cells[84][0] == 2

def test_completed_cell_detection(tmp_path, monkeypatch):
    runner = load_runner()
    d = tmp_path / "cell"
    assert not runner.complete_cell(d)

def test_tight_caps_cannot_be_raised(tmp_path):
    ledger = DailyTokenLedger(tmp_path / "ledger.json", hard_stops={"mini_nano": 2_200_000, "standard": 220_000})
    assert ledger.hard_stops == {"mini_nano": 1_500_000, "standard": 150_000}

def test_runner_model_caps():
    runner = load_runner()
    assert runner.DAY1_MODEL_CAPS == {"openai/gpt-5.4-nano": 750_000, "openai/gpt-5.4-mini": 750_000, "openai/gpt-5.4": 150_000}
