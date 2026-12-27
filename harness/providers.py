import json
import os
import re
import threading
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import httpx
import yaml

from .util import redact, write_json

class ProviderError(RuntimeError):
    pass

class BudgetExceeded(RuntimeError):
    pass

class TokenLimitExceeded(RuntimeError):
    pass

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict

@dataclass
class Response:
    text: str = ""
    tool_calls: list = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    cost_usd: float = 0.0
    raw: dict | None = None
    cache_write_tokens: int = 0

def decimal(value):
    try:
        result = Decimal(str(value))
    except Exception:
        raise ValueError("Invalid numeric amount") from None
    if not result.is_finite() or result < 0:
        raise ValueError("Amount must be finite and nonnegative")
    return result

class Budget:
    """Shared persistent spending ledger. Reserve a conservative bound before each call."""

    def __init__(self, max_usd=0, path=None):
        self.max_usd = decimal(max_usd)
        self.path = Path(path) if path else None
        self.lock = threading.RLock()
        self.calls = []
        self.reserved = Decimal("0")
        self.halted = False
        self._local = threading.local()
        if self.path and self.path.exists():
            data = json.loads(self.path.read_text())
            self.calls = data["calls"]
            self.halted = data.get("halted", False)
            # Never silently increase a previously saved cap.
            self.max_usd = min(self.max_usd, decimal(data["max_usd"]))

    @property
    def spent(self):
        return sum((decimal(c["cost_usd"]) for c in self.calls), Decimal("0"))

    def save(self):
        if self.path:
            write_json(self.path, {
                "max_usd": str(self.max_usd),
                "spent_usd": str(self.spent),
                "halted": self.halted,
                "calls": self.calls,
            })

    def reserve(self, amount):
        with self.lock:
            if self.halted:
                raise BudgetExceeded("Spending is halted after an accounting error")
            if self.spent + self.reserved + amount > self.max_usd:
                raise BudgetExceeded("The next request could exceed the approved spending cap")
            self.reserved += amount

    def settle(self, reserved, record):
        with self.lock:
            self.reserved -= reserved
            self.calls.append(record)
            capture = getattr(self._local, "capture", None)
            if capture is not None:
                capture.append(record)
            if self.spent > self.max_usd:
                self.halted = True
            self.save()

    def cancel(self, reserved):
        with self.lock:
            self.reserved -= reserved

def load_pricing(path=None):
    path = Path(path) if path else Path(__file__).with_name("pricing.yaml")
    data = yaml.safe_load(path.read_text()) or {}
    for name, rates in data.items():
        if not isinstance(rates, dict) or "input" not in rates or "output" not in rates:
            raise ValueError(f"Invalid pricing for {name}")
        for key, value in rates.items():
            decimal(value)
    return data

PROVIDERS = {
    "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
    "deepseek": ("https://api.deepseek.com/chat/completions", "DEEPSEEK_API_KEY"),
    "xai": ("https://api.x.ai/v1/chat/completions", "XAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/models", "GEMINI_API_KEY"),
}

def parse_model(spec):
    if not isinstance(spec, str) or "/" not in spec:
        raise ValueError("Model must use provider/model format")
    provider, model = spec.split("/", 1)
    if provider not in (*PROVIDERS, "mock") or not model:
        raise ValueError("Unknown provider or empty model name")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", model):
        raise ValueError("Invalid model name")
    return provider, model

def _int(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("Missing or invalid token usage")
    return value

class Client:
    def __init__(self, spec, budget=None, pricing=None, allow_live=False, transport=None, timeout=300):
        self.spec = spec
        self.provider, self.model = parse_model(spec)
        self.budget = budget if budget is not None else Budget(0)
        self.pricing = load_pricing() if pricing is None else pricing
        self.allow_live = allow_live
        self.transport = transport
        self.timeout = timeout
        self.is_mock = False

    def preflight(self):
        if not self.allow_live:
            raise ProviderError("Live API calls are disabled. Use --live only after approval.")
        if self.budget.max_usd <= 0:
            raise BudgetExceeded("Live calls require a positive spending cap")
        if self.spec not in self.pricing:
            raise ProviderError(f"No price configured for {self.spec}")
        key_name = PROVIDERS[self.provider][1]
        if not os.environ.get(key_name):
            raise ProviderError(f"Missing environment variable {key_name}")

    def _rates(self, input_tokens):
        p = self.pricing[self.spec]
        threshold = p.get("long_context_threshold")
        prefix = "long_" if threshold is not None and input_tokens > threshold else ""
        inp = decimal(p[prefix + "input"])
        out = decimal(p[prefix + "output"])
        cached = decimal(p.get(prefix + "cached_input", p[prefix + "input"]))
        return inp, out, cached

    def cost(self, inp, out, cached=0):
        a, b, c = self._rates(inp)
        return (Decimal(inp - cached) * a + Decimal(cached) * c + Decimal(out) * b) / Decimal(1_000_000)

    def input_bound(self, system, messages, tools):
        # UTF-8 byte count plus framing overhead is a conservative text-token bound.
        payload = json.dumps([system, messages, tools or []], ensure_ascii=False).encode("utf-8")
        return len(payload) + 2048 + 128 * (len(messages) + 1)

    def reservation(self, system, messages, tools, max_output):
        bound = self.input_bound(system, messages, tools)
        # Cache creation can cost more than ordinary input on some OpenAI models.
        p = self.pricing[self.spec]
        base = self.cost(bound, max_output)
        multiplier = decimal(p.get("input_reservation_multiplier", "1.5" if self.provider == "openai" else "1"))
        reserved = base + self.cost(bound, 0) * (multiplier - 1)
        if self.provider == "xai":
            # xAI reasoning tokens can exceed max_tokens, so reserve extra output.
            reserved += self.cost(0, max_output * 7)
        return reserved

    def complete(self, system, messages, tools=None, max_output=4096, label=""):
        self.preflight()
        if max_output <= 0:
            raise TokenLimitExceeded("No output tokens remain")
        reserved = self.reservation(system, messages, tools, max_output)
        self.budget.reserve(reserved)
        key = os.environ[PROVIDERS[self.provider][1]]
        try:
            if self.provider == "gemini":
                url = f"{PROVIDERS['gemini'][0]}/{self.model}:generateContent"
                headers = {"x-goog-api-key": key}
                body = self._gemini_body(system, messages, tools, max_output)
            elif self._uses_responses():
                url = "https://api.openai.com/v1/responses"
                headers = {"Authorization": f"Bearer {key}"}
                body = self._responses_body(system, messages, tools, max_output)
            else:
                url = PROVIDERS[self.provider][0]
                headers = {"Authorization": f"Bearer {key}"}
                body = self._openai_body(system, messages, tools, max_output)
        except Exception:
            self.budget.cancel(reserved)
            raise

        try:
            with httpx.Client(transport=self.transport, timeout=self.timeout, follow_redirects=False) as http:
                if getattr(self, "stream", False) and self.provider == "xai":
                    response = self._post_stream(http, url, headers, body)
                else:
                    response = http.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            self._uncertain(reserved, label, type(exc).__name__)
            raise ProviderError(f"{self.provider} request failed: {type(exc).__name__}") from None

        if response.status_code >= 400:
            # Do not retry automatically: a failed request may still have been billed.
            if response.status_code in (400, 401, 403, 404, 422, 429):
                self.budget.cancel(reserved)
            else:
                self._uncertain(reserved, label, f"HTTP {response.status_code}")
            detail = ""
            try:
                error = response.json().get("error", {})
                if isinstance(error, dict):
                    detail = ": " + redact(str(error.get("message", "")))[:500]
            except Exception:
                pass
            raise ProviderError(f"{self.provider} returned HTTP {response.status_code}{detail}")

        try:
            data = response.json()
            if self.provider == "gemini":
                result = self._parse_gemini(data)
            elif self._uses_responses():
                result = self._parse_responses(data)
            else:
                result = self._parse_openai(data)
        except Exception:
            self._uncertain(reserved, label, "invalid response or missing usage")
            self.budget.halted = True
            self.budget.save()
            raise ProviderError(f"{self.provider} returned an invalid response or missing token usage") from None

        cost = self.cost(result.input_tokens, result.output_tokens, result.cached_tokens)
        p = self.pricing[self.spec]
        if "cache_write" in p:
            threshold = p.get("long_context_threshold")
            prefix = "long_" if threshold is not None and result.input_tokens > threshold else ""
            a, _, _ = self._rates(result.input_tokens)
            write_rate = decimal(p[prefix + "cache_write"])
            cost += Decimal(result.cache_write_tokens) * (write_rate - a) / Decimal(1_000_000)
        ticks = None
        if self.provider == "xai":
            # xAI reports the exact billed cost: 1 USD = 10,000,000,000 ticks.
            ticks = (data.get("usage") or {}).get("cost_in_usd_ticks")
            if isinstance(ticks, int) and not isinstance(ticks, bool) and ticks >= 0:
                cost = Decimal(ticks) / Decimal(10_000_000_000)
            else:
                ticks = None
        result.cost_usd = float(cost)
        record = {
            "label": label, "model": self.spec,
            "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
            "cached_tokens": result.cached_tokens, "reasoning_tokens": result.reasoning_tokens,
            "cache_write_tokens": result.cache_write_tokens,
            "total_tokens": result.input_tokens + result.output_tokens,
            "cost_usd": str(cost), "estimated_usage": False,
        }
        if self.provider == "xai":
            record["cost_in_usd_ticks"] = ticks
            record["cost_source"] = "cost_in_usd_ticks" if ticks is not None else "pricing_table"

        self.budget.settle(reserved, record)
        if cost > reserved:
            self.budget.halted = True
            self.budget.save()
            raise BudgetExceeded("Provider usage exceeded the reserved amount; further calls are halted")
        return result

    def _post_stream(self, http, url, headers, body):
        """Stream an xAI chat completion and rebuild the non-streaming response shape.

        Streaming keeps bytes flowing during long reasoning turns, which avoids
        connections being dropped before the full response arrives.
        """
        body = dict(body, stream=True, stream_options={"include_usage": True})
        content, reasoning, tool_calls, usage, finish = [], [], {}, None, None
        role_seen = False
        with http.stream("POST", url, headers=headers, json=body) as resp:
            if resp.status_code >= 400:
                resp.read()
                return resp
            for line in resp.iter_lines():
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                chunk = json.loads(payload)
                if chunk.get("usage"):
                    usage = chunk["usage"]
                for choice in chunk.get("choices") or []:
                    delta = choice.get("delta") or {}
                    if delta.get("role"):
                        role_seen = True
                    if delta.get("content"):
                        content.append(delta["content"])
                    if delta.get("reasoning_content"):
                        reasoning.append(delta["reasoning_content"])
                    for tc in delta.get("tool_calls") or []:
                        slot = tool_calls.setdefault(tc.get("index", 0), {"id": None, "type": "function", "function": {"name": "", "arguments": ""}})
                        if tc.get("id"):
                            slot["id"] = tc["id"]
                        fn = tc.get("function") or {}
                        if fn.get("name"):
                            slot["function"]["name"] += fn["name"]
                        if fn.get("arguments"):
                            slot["function"]["arguments"] += fn["arguments"]
                    if choice.get("finish_reason"):
                        finish = choice["finish_reason"]
        if usage is None:
            raise ValueError("Stream ended without usage")
        message = {"role": "assistant", "content": "".join(content)}
        if tool_calls:
            message["tool_calls"] = [tool_calls[i] for i in sorted(tool_calls)]
        if reasoning:
            message["reasoning_content"] = "".join(reasoning)
        data = {"choices": [{"index": 0, "message": message, "finish_reason": finish}], "usage": usage}
        return httpx.Response(200, json=data)

    def _uncertain(self, reserved, label, reason):
        self.budget.settle(reserved, {
            "label": label, "model": self.spec, "input_tokens": None, "output_tokens": None,
            "cached_tokens": None, "reasoning_tokens": None, "total_tokens": None,
            "cost_usd": str(reserved), "estimated_usage": True, "error": redact(reason),
        })

    def _openai_body(self, system, messages, tools, max_output):
        converted = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant":
                item = {"role": "assistant", "content": m.get("content") or ""}
                if m.get("tool_calls"):
                    item["tool_calls"] = [
                        {"id": c["id"], "type": "function",
                         "function": {"name": c["name"], "arguments": json.dumps(c["arguments"])}}
                        for c in m["tool_calls"]
                    ]
                raw = m.get("raw") or {}
                if "reasoning_content" in raw:
                    item["reasoning_content"] = raw["reasoning_content"]
                converted.append(item)
            elif m["role"] == "tool":
                converted.append({"role": "tool", "tool_call_id": m["id"], "content": m["content"]})
            else:
                converted.append({"role": "user", "content": m["content"]})
        body = {"model": self.model, "messages": converted}
        body["max_completion_tokens" if self.provider == "openai" else "max_tokens"] = max_output
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
            body["parallel_tool_calls"] = False
        return body

    def _parse_openai(self, data):
        usage = data["usage"]
        inp = _int(usage["prompt_tokens"])
        out = _int(usage["completion_tokens"])
        details = usage.get("prompt_tokens_details") or {}
        cached = _int(details.get("cached_tokens", usage.get("prompt_cache_hit_tokens", 0)) or 0)
        reasoning = _int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) or 0)
        if cached > inp:
            raise ValueError("Invalid cached token count")
        writes = details.get("cache_write_tokens")
        if writes is None:
            # Conservatively count uncached input as cache writes if usage omits this field.
            writes = inp - cached if "cache_write" in self.pricing.get(self.spec, {}) else 0
        writes = _int(writes)
        if writes + cached > inp:
            raise ValueError("Invalid cache write token count")
        if self.provider == "xai" and usage.get("total_tokens") is not None:
            # xAI reports reasoning tokens outside completion_tokens on most calls.
            if _int(usage["total_tokens"]) == inp + out + reasoning:
                out = out + reasoning
        message = data["choices"][0]["message"]
        calls = []
        for i, c in enumerate(message.get("tool_calls") or []):
            args = c["function"].get("arguments") or "{}"
            try:
                args = json.loads(args)
            except (ValueError, TypeError):
                args = {"_invalid_arguments": str(args)}
            if not isinstance(args, dict):
                args = {"_invalid_arguments": str(args)}
            calls.append(ToolCall(c.get("id") or f"call_{i}", c["function"]["name"], args))
        raw = {}
        if message.get("reasoning_content") is not None:
            raw["reasoning_content"] = message["reasoning_content"]
        return Response(message.get("content") or "", calls, inp, out, cached, reasoning, raw=raw,
                        cache_write_tokens=writes)

    def _uses_responses(self):
        return self.provider == "openai" and self.model.startswith("gpt-6")

    def _responses_body(self, system, messages, tools, max_output):
        inputs = []
        for m in messages:
            if m["role"] == "assistant":
                raw = m.get("raw") or {}
                if "responses_output" in raw:
                    inputs.extend(raw["responses_output"])
                else:
                    if m.get("content"):
                        inputs.append({"role": "assistant", "content": m["content"]})
                    for c in m.get("tool_calls", []):
                        inputs.append({"type": "function_call", "call_id": c["id"],
                                       "name": c["name"], "arguments": json.dumps(c["arguments"])})
            elif m["role"] == "tool":
                inputs.append({"type": "function_call_output", "call_id": m["id"], "output": m["content"]})
            else:
                inputs.append({"role": "user", "content": m["content"]})
        body = {
            "model": self.model,
            "instructions": system,
            "input": inputs,
            "max_output_tokens": max_output,
            "store": False,
            "include": ["reasoning.encrypted_content"],
        }
        if tools:
            body["tools"] = [
                {"type": "function", "name": t["name"], "description": t["description"],
                 "parameters": t["parameters"], "strict": False}
                for t in tools
            ]
            body["parallel_tool_calls"] = False
        return body

    def _parse_responses(self, data):
        usage = data["usage"]
        inp = _int(usage["input_tokens"])
        out = _int(usage["output_tokens"])
        details = usage.get("input_tokens_details") or {}
        cached = _int(details.get("cached_tokens", 0) or 0)
        writes = details.get("cache_write_tokens")
        if writes is None:
            writes = inp - cached if "cache_write" in self.pricing.get(self.spec, {}) else 0
        writes = _int(writes)
        if cached + writes > inp:
            raise ValueError("Invalid cached token count")
        reasoning = _int((usage.get("output_tokens_details") or {}).get("reasoning_tokens", 0) or 0)
        texts, calls, preserved = [], [], []
        for item in data.get("output") or []:
            kind = item.get("type")
            if kind == "reasoning":
                kept = {"type": "reasoning", "summary": item.get("summary") or []}
                if item.get("encrypted_content") is not None:
                    kept["encrypted_content"] = item["encrypted_content"]
                preserved.append(kept)
            elif kind == "function_call":
                args = item.get("arguments") or "{}"
                try:
                    parsed = json.loads(args)
                except (ValueError, TypeError):
                    parsed = {"_invalid_arguments": str(args)}
                if not isinstance(parsed, dict):
                    parsed = {"_invalid_arguments": str(parsed)}
                calls.append(ToolCall(item["call_id"], item["name"], parsed))
                preserved.append({"type": "function_call", "call_id": item["call_id"],
                                  "name": item["name"], "arguments": args})
            elif kind == "message":
                content = []
                for part in item.get("content") or []:
                    if part.get("type") == "output_text":
                        texts.append(part.get("text", ""))
                        content.append({"type": "output_text", "text": part.get("text", ""),
                                        "annotations": []})
                    elif part.get("type") == "refusal":
                        texts.append(part.get("refusal", ""))
                if content:
                    preserved.append({"type": "message", "role": "assistant", "content": content})
        return Response("".join(texts), calls, inp, out, cached, reasoning,
                        raw={"responses_output": preserved}, cache_write_tokens=writes)

    def _gemini_body(self, system, messages, tools, max_output):
        contents = []
        for m in messages:
            if m["role"] == "user":
                contents.append({"role": "user", "parts": [{"text": m["content"]}]})
            elif m["role"] == "assistant":
                raw = m.get("raw") or {}
                if "gemini_parts" in raw:
                    parts = raw["gemini_parts"]
                else:
                    parts = []
                    if m.get("content"):
                        parts.append({"text": m["content"]})
                    for c in m.get("tool_calls", []):
                        parts.append({"functionCall": {"name": c["name"], "args": c["arguments"]}})
                contents.append({"role": "model", "parts": parts})
            elif m["role"] == "tool":
                fn = {"name": m["name"], "response": {"result": m["content"]}}
                if m.get("gemini_id"):
                    fn["id"] = m["gemini_id"]
                if contents and contents[-1]["role"] == "user" and "functionResponse" in contents[-1]["parts"][0]:
                    contents[-1]["parts"].append({"functionResponse": fn})
                else:
                    contents.append({"role": "user", "parts": [{"functionResponse": fn}]})
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": max_output},
        }
        if tools:
            declarations = []
            for t in tools:
                declaration = {"name": t["name"], "description": t["description"]}
                if t["parameters"].get("properties"):
                    declaration["parameters"] = t["parameters"]
                declarations.append(declaration)
            body["tools"] = [{"functionDeclarations": declarations}]
        return body

    def _parse_gemini(self, data):
        usage = data["usageMetadata"]
        inp = _int(usage.get("promptTokenCount", 0)) + _int(usage.get("toolUsePromptTokenCount", 0))
        thoughts = _int(usage.get("thoughtsTokenCount", 0))
        out = _int(usage.get("candidatesTokenCount", 0)) + thoughts
        cached = _int(usage.get("cachedContentTokenCount", 0))
        if "promptTokenCount" not in usage or cached > inp:
            raise ValueError("Invalid token usage")
        candidates = data.get("candidates") or []
        parts = (candidates[0].get("content") or {}).get("parts", []) if candidates else []
        texts, calls = [], []
        for i, part in enumerate(parts):
            if "text" in part and not part.get("thought"):
                texts.append(part["text"])
            if "functionCall" in part:
                call = part["functionCall"]
                calls.append(ToolCall(call.get("id") or f"gemini_{i}", call["name"], call.get("args") or {}))
        return Response("".join(texts), calls, inp, out, cached, thoughts, raw={"gemini_parts": parts})
