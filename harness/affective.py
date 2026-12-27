import hashlib
import importlib
import re
from dataclasses import dataclass, asdict
from pathlib import Path

import yaml

MODES = ("explore", "implement", "step_back_root_cause", "verify")

def error_hash(text):
    normalized = re.sub(r"\b\d+(?:\.\d+)?s\b", "", str(text))
    normalized = re.sub(r"/tmp/[^\s:]+", "/tmp/work", normalized)
    normalized = re.sub(r"\bline \d+\b", "line N", normalized)
    return hashlib.sha256(normalized.strip().encode()).hexdigest()[:16]

@dataclass
class State:
    frustration: float = 0.0
    confidence: float = 0.5
    curiosity: float = 0.5
    mode: str = "explore"
    consecutive_failures: int = 0
    repeated_errors: int = 0
    zero_diff_retries: int = 0
    last_error_hash: str | None = None
    recovery_reads: int = 0
    transitions: int = 0

class AffectiveState:
    def __init__(self, config=None):
        self.config = {
            "frustration_threshold": 0.7,
            "failure_threshold": 2,
            "recovery_reads": 2,
        }
        self.config.update(config or {})
        self.state = State()

    def observe(self, event):
        s = self.state
        before = s.mode
        kind = event.get("tool")
        ok = bool(event.get("ok"))
        changed = bool(event.get("changed"))

        if kind in ("read_file", "list_files") and ok:
            s.curiosity = min(1.0, s.curiosity + 0.05)
            if s.mode == "step_back_root_cause":
                s.recovery_reads += 1
                if s.recovery_reads >= self.config["recovery_reads"]:
                    s.mode = "implement"
                    s.frustration = 0.3
                    s.consecutive_failures = 0
                    s.repeated_errors = 0
                    s.zero_diff_retries = 0
                    s.recovery_reads = 0
            elif s.mode == "explore":
                s.mode = "implement"

        elif kind in ("write_file", "patch_file"):
            if ok and changed:
                s.zero_diff_retries = 0
                if s.mode != "step_back_root_cause":
                    s.mode = "verify"
            else:
                s.zero_diff_retries += 1
                s.frustration = min(1.0, s.frustration + 0.35)
                s.curiosity = min(1.0, s.curiosity + 0.15)

        elif kind == "run_tests":
            if ok:
                s.confidence = min(1.0, s.confidence + 0.3)
                s.frustration = max(0.0, s.frustration - 0.5)
                s.consecutive_failures = 0
                s.repeated_errors = 0
                s.zero_diff_retries = 0
                s.last_error_hash = None
                s.mode = "verify"
                s.recovery_reads = 0
            else:
                h = error_hash(event.get("error", ""))
                s.repeated_errors = s.repeated_errors + 1 if h == s.last_error_hash else 1
                s.last_error_hash = h
                s.consecutive_failures += 1
                s.frustration = min(1.0, s.frustration + 0.35 + (0.15 if s.repeated_errors > 1 else 0))
                s.confidence = max(0.0, s.confidence - 0.2)
                s.curiosity = min(1.0, s.curiosity + 0.2)

        elif not ok:
            s.frustration = min(1.0, s.frustration + 0.2)

        stuck = (
            s.frustration >= self.config["frustration_threshold"]
            or s.consecutive_failures >= self.config["failure_threshold"]
            or s.repeated_errors >= 2
            or s.zero_diff_retries >= 2
        )
        if stuck and s.mode != "step_back_root_cause" and not (kind == "run_tests" and ok):
            s.mode = "step_back_root_cause"
            s.recovery_reads = 0

        if before != s.mode:
            s.transitions += 1
        return self.snapshot()

    def snapshot(self):
        data = asdict(self.state)
        for key in ("frustration", "confidence", "curiosity"):
            data[key] = round(data[key], 4)
        return data

    def instruction(self):
        instructions = {
            "explore": "Read the relevant modules and trace how data and control flow between them.",
            "implement": "Implement a general fix at the source of the problem, preserving existing interfaces.",
            "step_back_root_cause": "Stop repeating the current approach. Re-read the requirements and inspect at least two relevant files or callers. Identify the shared root cause before making another change.",
            "verify": "Run the visible tests and review the diff. Check boundary cases and interactions between modules before finishing.",
        }
        s = self.snapshot()
        return (
            f"[Working state] mode={s['mode']}; frustration={s['frustration']:.2f}; "
            f"confidence={s['confidence']:.2f}; curiosity={s['curiosity']:.2f}.\n"
            + instructions[s["mode"]]
        )

def load_condition(path):
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid condition: {path}")
    for key in ("id", "prompt", "ownership", "affective"):
        if key not in data:
            raise ValueError(f"Condition {path} is missing {key}")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", str(data["id"])):
        raise ValueError("Invalid condition id")
    if not isinstance(data["prompt"], str) or not data["prompt"].strip():
        raise ValueError("Condition prompt must be nonempty")
    if not isinstance(data["ownership"], bool) or not isinstance(data["affective"], dict):
        raise ValueError("Invalid condition factors")
    if not isinstance(data["affective"].get("enabled"), bool):
        raise ValueError("affective.enabled must be boolean")
    return data

def make_controller(condition):
    config = dict(condition["affective"])
    if not config.pop("enabled"):
        return None
    plugin = config.pop("plugin", None)
    if plugin:
        module, name = plugin.split(":", 1)
        return getattr(importlib.import_module(module), name)(config)
    return AffectiveState(config)
