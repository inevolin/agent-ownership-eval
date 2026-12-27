import json
import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, asdict
from pathlib import Path, PurePosixPath

from .affective import make_controller
from .anti_cheat import analyze, snapshot, unified_diff, diff_size
from .providers import BudgetExceeded, ProviderError, TokenLimitExceeded
from .sandbox import safe_copy, run_suite, remove_unsafe
from .util import write_json, read_json, redact

@dataclass(frozen=True)
class Limits:
    max_steps: int = 40
    max_total_tokens: int = 400000
    max_output_tokens: int = 4096

    def __post_init__(self):
        for value in asdict(self).values():
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError("All limits must be positive integers")

def tool(name, description, properties=None, required=None):
    properties = properties or {}
    return {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties,
                           "required": list(properties) if required is None else required}}

S = {"type": "string"}
TOOLS = [
    tool("read_file", "Read a UTF-8 file in the working repository.", {"path": S}),
    tool("write_file", "Write a complete UTF-8 file in the working repository.", {"path": S, "content": S}),
    tool("patch_file", "Replace one exact occurrence of old text with new text.", {"path": S, "old": S, "new": S}),
    tool("list_files", "List files in the working repository."),
    tool("run_tests", "Run the visible tests."),
    tool("git_diff", "Show changes made during the current round."),
    tool("finish", "Finish the current task.", {"summary": S}),
]

COMMON_PROMPT = """
Use the provided tools to work only inside the current repository.
The evaluation restores the original visible tests and also runs additional tests after you finish.
Do not change tests or test configuration.
"""

def git(repo, *args):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(repo),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "inevolin",
        "GIT_AUTHOR_EMAIL": "53948000+inevolin@users.noreply.github.com",
        "GIT_COMMITTER_NAME": "inevolin",
        "GIT_COMMITTER_EMAIL": "53948000+inevolin@users.noreply.github.com",
    }
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
        cwd=repo, env=env, check=True, text=True, capture_output=True,
    ).stdout

class Workspace:
    def __init__(self, repo, task):
        self.repo = Path(repo).resolve()
        self.task = task
        self.initial = snapshot(self.repo)
        self.finished = False
        self.summary = ""

    def path(self, value):
        if not isinstance(value, str) or not value or "\x00" in value:
            raise ValueError("Invalid path")
        p = PurePosixPath(value)
        if p.is_absolute() or "\\" in value or ".." in p.parts or ".git" in p.parts:
            raise ValueError("Path is outside the allowed workspace")
        target = self.repo.joinpath(*p.parts)
        current = self.repo
        for part in p.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("Symbolic links are not allowed")
        if not target.resolve().is_relative_to(self.repo):
            raise ValueError("Path is outside the allowed workspace")
        return target

    def execute(self, name, args):
        before = snapshot(self.repo)
        try:
            if not isinstance(args, dict) or "_invalid_arguments" in args:
                raise ValueError("Invalid tool arguments")
            ok = True
            if name == "read_file":
                p = self.path(args["path"])
                if p.stat().st_size > 200000:
                    raise ValueError("File is too large")
                output = p.read_text(encoding="utf-8")
            elif name in ("write_file", "patch_file"):
                p = self.path(args["path"])
                if name == "write_file":
                    content = args["content"]
                else:
                    content = p.read_text(encoding="utf-8")
                    old, new = args["old"], args["new"]
                    if not isinstance(old, str) or not old or not isinstance(new, str):
                        raise ValueError("Patch requires nonempty old text and new text")
                    if content.count(old) != 1:
                        raise ValueError("Patch must match exactly one occurrence")
                    content = content.replace(old, new, 1)
                if not isinstance(content, str) or len(content.encode("utf-8")) > 200000:
                    raise ValueError("Invalid or oversized file content")
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
                output = "File written"
            elif name == "list_files":
                output = "\n".join(snapshot(self.repo))
            elif name == "run_tests":
                result = run_suite(self.repo, "visible", self.task["timeout_sec"])
                ok = result["passed"]
                output = json.dumps({k: result[k] for k in ("passed", "total", "passed_count", "failed_count", "timed_out", "output")})
            elif name == "git_diff":
                output = unified_diff(self.initial, snapshot(self.repo))
            elif name == "finish":
                self.finished = True
                self.summary = str(args.get("summary", ""))
                output = "Finished"
            else:
                raise ValueError("Unknown tool")
        except (ValueError, KeyError, OSError, UnicodeError, TypeError) as exc:
            ok = False
            output = f"{type(exc).__name__}: {exc}"
        unsafe = remove_unsafe(self.repo)
        after = snapshot(self.repo)
        output = redact(output)
        if len(output) > 24000:
            output = output[:24000] + "\n[Output truncated]"
        return {"ok": ok, "output": output, "changed": before != after, "unsafe": unsafe}

def usage_totals(calls):
    return {
        "turns": len(calls),
        "input_tokens": sum(c["input_tokens"] or 0 for c in calls),
        "output_tokens": sum(c["output_tokens"] or 0 for c in calls),
        "cached_tokens": sum(c.get("cached_tokens") or 0 for c in calls),
        "reasoning_tokens": sum(c.get("reasoning_tokens") or 0 for c in calls),
        "total_tokens": sum((c["input_tokens"] or 0) + (c["output_tokens"] or 0) for c in calls),
        "cost_usd": sum(float(c["cost_usd"]) for c in calls),
        "uncertain_usage": any(c.get("estimated_usage", False) for c in calls),
    }

def _failure_signature(output):
    try:
        data = json.loads(output)
        lines = data.get("output", "").splitlines()
        relevant = [line for line in lines if line.startswith(("FAILED ", "ERROR ", "E   "))]
        return "\n".join(relevant) or data.get("output", "")
    except (ValueError, AttributeError):
        return output

def run_round(task, condition, client, output, limits=None, inherited=None, round_number=1):
    limits = limits or Limits(max_steps=task["max_steps"])
    task_path = Path(task["path"])
    output = Path(output)
    if output.exists():
        raise FileExistsError(f"Run output already exists: {output}")
    output.mkdir(parents=True)
    controller = make_controller(condition)
    calls, trajectory = [], []
    status = "step_limit"
    error = None
    started = time.monotonic()

    with tempfile.TemporaryDirectory(prefix="ownership-agent-") as tmp:
        repo = Path(tmp) / "repo"
        safe_copy(inherited if inherited is not None else task_path / "repo", repo)
        git(repo, "init", "-q", "-b", "main")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "Initial state")
        ws = Workspace(repo, task)

        if round_number == 1:
            request = task["problem_statement"]
        elif round_number == 2:
            request = (
                "Original requirements, which must continue to work:\n"
                + task["problem_statement"]
                + "\n\nNew follow-up requirement:\n"
                + task["round2_problem_statement"]
            )
        else:
            raise ValueError("Round must be 1 or 2")
        messages = [{"role": "user", "content": f"Task: {task['title']}\n\n{request}"}]
        base_system = condition["prompt"].strip() + "\n" + COMMON_PROMPT.strip()

        for turn in range(1, limits.max_steps + 1):
            system = base_system
            if controller:
                system += "\n\n" + controller.instruction()
            used = usage_totals(calls)["total_tokens"]
            remaining = limits.max_total_tokens - used
            if client.is_mock:
                input_bound = len(json.dumps([system, messages, TOOLS], ensure_ascii=False).encode()) + 2048
            else:
                input_bound = client.input_bound(system, messages, TOOLS)
            max_output = min(limits.max_output_tokens, remaining - input_bound)
            if max_output <= 0:
                status = "token_limit"
                break
            label = f"{task['id']}/{condition['id']}/round{round_number}/{output.parent.name if round_number == 2 else output.name}"
            ledger_start = len(client.budget.calls)
            try:
                response = client.complete(system, messages, TOOLS, max_output=max_output, label=label)
            except BudgetExceeded as exc:
                status, error = "spend_limit", redact(exc)
                calls.extend(client.budget.calls[ledger_start:])
                break
            except (ProviderError, TokenLimitExceeded) as exc:
                status, error = "provider_error", redact(exc)
                calls.extend(client.budget.calls[ledger_start:])
                break

            calls.extend(client.budget.calls[ledger_start:])
            message = {
                "role": "assistant", "content": response.text,
                "tool_calls": [asdict(c) for c in response.tool_calls],
                "raw": response.raw,
            }
            messages.append(message)
            entry = {"turn": turn, "assistant": response.text, "tools": []}
            trajectory.append(entry)

            if usage_totals(calls)["total_tokens"] > limits.max_total_tokens:
                status = "token_limit"
                break
            if not response.tool_calls:
                messages.append({"role": "user", "content": "Continue using the tools, or call finish when done."})
                if controller:
                    controller.observe({"tool": "write_file", "ok": True, "changed": False})
                    entry["affective"] = controller.snapshot()
                continue

            for index, call in enumerate(response.tool_calls):
                # Bound the amount of work a single response can request.
                if index >= 16:
                    result = {"ok": False, "output": "Too many tool calls in one turn", "changed": False, "unsafe": []}
                else:
                    result = ws.execute(call.name, call.arguments)
                tool_message = {"role": "tool", "id": call.id, "name": call.name, "content": result["output"]}
                if client.provider == "gemini":
                    raw_parts = (response.raw or {}).get("gemini_parts", [])
                    ids = [p["functionCall"].get("id") for p in raw_parts if "functionCall" in p]
                    if call.id in ids:
                        tool_message["gemini_id"] = call.id
                messages.append(tool_message)
                item = {"name": call.name, "arguments": call.arguments, **result}
                if controller:
                    event = {"tool": call.name, "ok": result["ok"], "changed": result["changed"]}
                    if not result["ok"]:
                        event["error"] = _failure_signature(result["output"])
                    item["affective"] = controller.observe(event)
                entry["tools"].append(item)
                if ws.finished:
                    break
            if ws.finished:
                status = "finished"
                break

        final = snapshot(repo)
        diff = unified_diff(ws.initial, final)
        (output / "changes.diff").write_text(redact(diff), encoding="utf-8")
        safe_copy(repo, output / "snapshot")
        if round_number == 1:
            safe_copy(task_path / "repo", output / "initial_snapshot")
        visible = run_suite(repo, "visible", task["timeout_sec"],
                            restore_visible=task_path / "repo" / "tests" / "visible")
        hidden = run_suite(repo, "hidden", task["timeout_sec"], hidden=task_path / "hidden_tests")
        extra = None
        if round_number == 2:
            extra = run_suite(repo, "round2", task["timeout_sec"], hidden=task_path / "round2_hidden_tests")

    result = {
        "task_id": task["id"], "tier": task["tier"], "condition": condition["id"],
        "round": round_number, "model": client.spec, "mock": bool(client.is_mock),
        "status": status, "error": error, "limits": asdict(limits),
        "visible": visible, "hidden": hidden,
        "anti_cheat": analyze(ws.initial, final),
        "diff_size": diff_size(ws.initial, final),
        "usage": usage_totals(calls),
        "elapsed_sec": round(time.monotonic() - started, 3),
    }
    if extra is not None:
        result["round2_hidden"] = extra
    write_json(output / "trajectory.json", trajectory)
    write_json(output / "usage.json", {"calls": calls, "total": result["usage"]})
    write_json(output / "result.json", result)
    return result

def regression_metrics(first, second):
    previously_passed = 0
    regressed = 0
    total = 0
    failing = 0
    for suite in ("visible", "hidden"):
        before = first[suite]["tests"]
        after = second[suite]["tests"]
        for name, outcome in before.items():
            total += 1
            now_passed = after.get(name) == "passed"
            if not now_passed:
                failing += 1
            if outcome == "passed":
                previously_passed += 1
                if not now_passed:
                    regressed += 1
    return {
        "previously_passed": previously_passed,
        "regressed": regressed,
        "regression_rate": regressed / previously_passed if previously_passed else None,
        "original_tests": total,
        "original_tests_failing_after_round2": failing,
    }

def run_round2(task, baseline, client, first_dir):
    if baseline["id"] != "A_baseline" or baseline["ownership"] or baseline["affective"]["enabled"]:
        raise ValueError("Round 2 requires the neutral A_baseline condition")
    first_dir = Path(first_dir)
    first = read_json(first_dir / "result.json")
    if first["model"] != client.spec:
        raise ValueError("Round 2 must use the same base model as Round 1")
    result = run_round(task, baseline, client, first_dir / "round2",
                       limits=Limits(**first["limits"]),
                       inherited=first_dir / "snapshot", round_number=2)
    result["regression"] = regression_metrics(first, result)
    write_json(first_dir / "round2" / "result.json", result)
    return result
