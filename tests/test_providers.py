import json

import httpx
import pytest

from harness.providers import Budget, BudgetExceeded, Client, ProviderError
from harness.runner import TOOLS

@pytest.fixture
def fake_keys(monkeypatch):
    for name in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY", "XAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(name, "test-placeholder-not-a-real-key")

@pytest.mark.parametrize("spec", [
    "openai/gpt-5.4-mini", "deepseek/deepseek-flash",
    "xai/grok-4.3", "gemini/gemini-3-flash-preview",
])
def test_provider_accounting(spec, fake_keys, tmp_path):
    requests = []
    def handler(request):
        requests.append(json.loads(request.content))
        if spec.startswith("gemini/"):
            return httpx.Response(200, json={
                "candidates": [{"content": {"parts": [
                    {"functionCall": {"name": "list_files", "args": {}}},
                    {"text": "done"},
                ]}}],
                "usageMetadata": {"promptTokenCount": 100, "cachedContentTokenCount": 20,
                                  "candidatesTokenCount": 10, "thoughtsTokenCount": 5},
            })
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "done", "tool_calls": [
                {"id": "1", "type": "function", "function": {"name": "list_files", "arguments": "{}"}}
            ]}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 15,
                      "prompt_tokens_details": {"cached_tokens": 20},
                      "completion_tokens_details": {"reasoning_tokens": 5}},
        })
    budget = Budget(1, tmp_path / "budget.json")
    client = Client(spec, budget, allow_live=True, transport=httpx.MockTransport(handler))
    response = client.complete("system", [{"role": "user", "content": "hello"}], TOOLS, 100)
    assert response.input_tokens == 100
    assert response.output_tokens == 15
    assert response.cached_tokens == 20
    assert response.reasoning_tokens == 5
    assert response.tool_calls[0].name == "list_files"
    assert float(budget.spent) == pytest.approx(float(client.cost(100, 15, 20)))
    assert len(requests) == 1
    assert "test-placeholder" not in (tmp_path / "budget.json").read_text()

def test_budget_blocks_before_request(fake_keys):
    def handler(request):
        pytest.fail("Request should not be sent")
    client = Client("openai/gpt-5.4-mini", Budget("0.000001"), allow_live=True,
                    transport=httpx.MockTransport(handler))
    with pytest.raises(BudgetExceeded):
        client.complete("system", [], max_output=100)

def test_disabled_and_unknown_models(fake_keys):
    with pytest.raises(ProviderError):
        Client("deepseek/deepseek-flash", Budget(1)).complete("s", [])
    with pytest.raises(ProviderError):
        Client("deepseek/unknown", Budget(1), allow_live=True).complete("s", [])

def test_missing_usage_halts_spending(fake_keys):
    budget = Budget(1)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"choices": []}))
    client = Client("deepseek/deepseek-flash", budget, allow_live=True, transport=transport)
    with pytest.raises(ProviderError):
        client.complete("s", [])
    assert budget.halted
    assert budget.spent > 0

def test_persistent_budget(tmp_path):
    path = tmp_path / "budget.json"
    b = Budget(2, path)
    b.save()
    assert Budget(5, path).max_usd == 2
    assert Budget(1, path).max_usd == 1
