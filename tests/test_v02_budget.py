import importlib.util
from decimal import Decimal

import pytest

from harness.providers import Budget, BudgetExceeded
from harness.util import ROOT

def load_script():
    spec = importlib.util.spec_from_file_location("run_v02", ROOT / "scripts" / "run_v02.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def test_shared_v02_budget(tmp_path, monkeypatch):
    module = load_script()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    budget = module.SharedBudget()
    budget.phase.calibration = True
    budget.reserve(Decimal("4.00"))
    budget.settle(Decimal("4.00"), {"label": "calibration/test", "cost_usd": "4.00"})
    with pytest.raises(BudgetExceeded):
        budget.reserve(Decimal("1.00"))
    budget.phase.calibration = False
    budget.reserve(Decimal("30.00"))
    budget.settle(Decimal("30.00"), {"label": "coding/test", "cost_usd": "30.00"})
    with pytest.raises(BudgetExceeded):
        budget.reserve(Decimal("0.01"))
    restored = module.SharedBudget()
    assert restored.spent == Decimal("34.00")
    assert restored.calibration_spent() == Decimal("4.00")
