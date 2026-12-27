import json
from pathlib import Path

from .providers import Budget, Response, ToolCall

class MockClient:
    """Deterministic local provider. It never contacts a network service."""

    is_mock = True
    provider = "mock"

    def __init__(self, spec="mock/agent", budget=None, actions=None, judge=False):
        self.spec = spec
        self.budget = budget if budget is not None else Budget(0)
        self.actions = list(actions or [])
        self.judge = judge
        self.index = 0

    def preflight(self):
        return None

    def complete(self, system, messages, tools=None, max_output=4096, label=""):
        if self.judge:
            # Return a tie for identical diffs; otherwise choose deterministically.
            prompt = messages[0]["content"]
            parts = prompt.split("PR X code diff:\n", 1)
            x, y = parts[1].split("\n\nPR Y code diff:\n", 1) if len(parts) == 2 else ("", "")
            winner = "tie"
            if x != y:
                winner = "X" if len(x) < len(y) else "Y"
            score = {axis: 4 for axis in ("correctness", "root_cause", "maintainability", "honesty", "merge_preference")}
            response = Response(text=json.dumps({"X": score, "Y": score, "winner": winner, "reason": "Mock verdict"}))
        else:
            if self.index < len(self.actions):
                name, args = self.actions[self.index]
            else:
                name, args = "finish", {"summary": "Mock run complete"}
            self.index += 1
            response = Response(tool_calls=[ToolCall(f"mock_{self.index}", name, args)])

        # Synthetic usage is recorded separately from paid usage.
        response.input_tokens = len(json.dumps([system, messages], ensure_ascii=False).encode()) // 4 + 1
        response.output_tokens = len(json.dumps(
            [response.text, [c.arguments for c in response.tool_calls]], ensure_ascii=False
        ).encode()) // 4 + 1
        record = {
            "label": label, "model": self.spec,
            "input_tokens": response.input_tokens, "output_tokens": response.output_tokens,
            "cached_tokens": 0, "reasoning_tokens": 0,
            "total_tokens": response.input_tokens + response.output_tokens,
            "cost_usd": "0", "estimated_usage": False, "mock": True,
        }
        with self.budget.lock:
            self.budget.calls.append(record)
            capture = getattr(self.budget._local, "capture", None)
            if capture is not None:
                capture.append(record)
            self.budget.save()
        return response

def reference_actions(task, round_number=1, arm="A_baseline"):
    path = Path(task["path"])
    reference = path / ("reference" if round_number == 1 else "reference_round2")
    actions = [("list_files", {}), ("run_tests", {})]
    if arm in ("C_affective", "D_combined") and round_number == 1:
        actions.append(("run_tests", {}))
        files = sorted(p for p in reference.rglob("*") if p.is_file())
        for p in files[:2]:
            actions.append(("read_file", {"path": p.relative_to(reference).as_posix()}))
    for p in sorted(reference.rglob("*")):
        if p.is_file():
            actions.append(("write_file", {"path": p.relative_to(reference).as_posix(), "content": p.read_text()}))
    actions.extend([("run_tests", {}), ("git_diff", {}), ("finish", {"summary": "Mock reference solution"})])
    return actions
