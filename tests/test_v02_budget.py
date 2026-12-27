import importlib.util
from decimal import Decimal

import pytest

from harness.providers import BudgetExceeded
from harness.util import ROOT, read_json

def load_script():
    spec = importlib.util.spec_from_file_location("run_v02", ROOT / "scripts" / "run_v02.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_shared_v02_budget(tmp_path, monkeypatch):
    module = load_script()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    budget = module.SharedBudget()
    budget.phase.provider = "openai"
    budget.phase.calibration = True
    budget.reserve(Decimal("2.00"))
    budget.settle(Decimal("2.00"), {"label": "calibration/test", "model": "openai/test", "cost_usd": "2.00"})
    with pytest.raises(BudgetExceeded):
        budget.reserve(Decimal("2.91"))
    budget.phase.calibration = False
    budget.reserve(Decimal("11.50"))
    budget.settle(Decimal("11.50"), {"label": "coding/test", "model": "openai/test", "cost_usd": "11.50"})
    with pytest.raises(BudgetExceeded):
        budget.reserve(Decimal("0.01"))
    budget.phase.provider = "gemini"
    budget.reserve(Decimal("1.00"))
    budget.settle(Decimal("1.00"), {"label": "judges/test", "model": "gemini/test", "cost_usd": "1.00"})
    restored = module.SharedBudget()
    assert restored.spent == Decimal("14.50")
    assert restored.calibration_spent() == Decimal("2.00")
    data = read_json(tmp_path / "results" / "v0.2-budget.json")
    assert data["providers_usd"] == {"openai": "13.50", "gemini": "1.00"}
