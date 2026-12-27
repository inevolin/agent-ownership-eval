"""Daily UTC free-tier token guard for the v0.3 study.

Counts full input_tokens + output_tokens (cached input is NOT subtracted).
Reserves a conservative bound before every call and settles the real usage after it.
All state is saved to the ledger file after every change, under an exclusive file lock,
so parallel model workers and restarts share one ledger.
"""
import fcntl
import json
import os
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .providers import BudgetExceeded
from .util import write_json

MINI_NANO_MODELS = (
    "gpt-5.4-mini", "gpt-5.4-nano", "gpt-5-mini", "gpt-5-nano",
    "gpt-4.1-mini", "gpt-4.1-nano", "gpt-4o-mini", "o3-mini", "o4-mini",
)
STANDARD_MODELS = ("gpt-5.4", "gpt-5.2", "gpt-5.1", "gpt-5", "gpt-4.1", "gpt-4o", "o1", "o3")

POOL_LIMITS = {"mini_nano": 2_500_000, "standard": 250_000}
# Preregistered ceilings were 2,200,000 and 220,000. On 2026-12-27 Ilja asked to keep OpenAI usage light,
# so the operational stops are tighter. Stops can be lowered but never raised above these values.
POOL_HARD_STOPS = {"mini_nano": 1_500_000, "standard": 150_000}


class DailyTokenLimit(BudgetExceeded):
    pass


def pool_for(spec):
    provider, _, model = spec.partition("/")
    if provider != "openai":
        raise ValueError(f"{spec} is not a free-tier OpenAI model")
    if model in MINI_NANO_MODELS:
        return "mini_nano"
    if model in STANDARD_MODELS:
        return "standard"
    raise ValueError(f"{spec} is not in a free daily pool; v0.3 refuses paid models")


def utc_day(now=None):
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%d")


class DailyTokenLedger:
    def __init__(self, path, hard_stops=None, clock=None):
        self.path = Path(path)
        self.hard_stops = dict(POOL_HARD_STOPS)
        if hard_stops:
            for pool, value in hard_stops.items():
                # Never allow a stop above the preregistered hard stop.
                self.hard_stops[pool] = min(self.hard_stops[pool], int(value))
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _locked(self):
        with self.lock:
            lock_path = self.path.with_suffix(".lock")
            with open(lock_path, "a+") as handle:
                fcntl.flock(handle, fcntl.LOCK_EX)
                try:
                    data = json.loads(self.path.read_text()) if self.path.exists() else {"days": {}}
                    yield data
                    write_json(self.path, data)
                finally:
                    fcntl.flock(handle, fcntl.LOCK_UN)

    def _day(self, data):
        day = utc_day(self.clock())
        entry = data["days"].setdefault(day, {})
        for pool in POOL_HARD_STOPS:
            entry.setdefault(pool, {"used": 0, "reservations": {}, "by_model": {}, "calls": 0, "uncertain_calls": 0})
        return day, entry

    def today(self):
        with self._locked() as data:
            day, entry = self._day(data)
            return day, json.loads(json.dumps(entry))

    def used(self, pool, entry):
        p = entry[pool]
        return p["used"] + sum(p["reservations"].values())

    def remaining(self, spec, model_cap=None):
        pool = pool_for(spec)
        with self._locked() as data:
            _, entry = self._day(data)
            left = self.hard_stops[pool] - self.used(pool, entry)
            if model_cap is not None:
                left = min(left, model_cap - entry[pool]["by_model"].get(spec, 0))
            return left

    def reserve(self, spec, tokens, model_cap=None):
        pool = pool_for(spec)
        tokens = int(tokens)
        with self._locked() as data:
            day, entry = self._day(data)
            p = entry[pool]
            if self.used(pool, entry) + tokens > self.hard_stops[pool]:
                raise DailyTokenLimit(f"{pool} pool would pass its daily hard stop of {self.hard_stops[pool]} tokens")
            if model_cap is not None and p["by_model"].get(spec, 0) + sum(
                v for k, v in p["reservations"].items() if k.startswith(spec + "#")
            ) + tokens > model_cap:
                raise DailyTokenLimit(f"{spec} would pass its model cap of {model_cap} tokens today")
            rid = f"{spec}#{os.getpid()}#{threading.get_ident()}#{len(p['reservations'])}#{datetime.now(timezone.utc).timestamp()}"
            p["reservations"][rid] = tokens
            return {"id": rid, "day": day, "pool": pool, "spec": spec, "tokens": tokens}

    def settle(self, reservation, input_tokens, output_tokens, label="", uncertain=False):
        with self._locked() as data:
            entry = data["days"].setdefault(reservation["day"], {})
            for pool in POOL_HARD_STOPS:
                entry.setdefault(pool, {"used": 0, "reservations": {}, "by_model": {}, "calls": 0, "uncertain_calls": 0})
            p = entry[reservation["pool"]]
            reserved = p["reservations"].pop(reservation["id"], reservation["tokens"])
            if input_tokens is None or output_tokens is None:
                counted = reserved
                uncertain = True
            else:
                counted = int(input_tokens) + int(output_tokens)
            p["used"] += counted
            p["by_model"][reservation["spec"]] = p["by_model"].get(reservation["spec"], 0) + counted
            p["calls"] += 1
            if uncertain:
                p["uncertain_calls"] += 1
            if p["used"] > self.hard_stops[reservation["pool"]]:
                p["over_hard_stop"] = True
            return counted

    def release(self, reservation):
        with self._locked() as data:
            entry = data["days"].get(reservation["day"], {})
            p = entry.get(reservation["pool"])
            if p:
                p["reservations"].pop(reservation["id"], None)

    def recover_stale_reservations(self):
        """Count reservations left by a crashed process as fully used (conservative)."""
        with self._locked() as data:
            moved = 0
            for day, entry in data["days"].items():
                for pool in POOL_HARD_STOPS:
                    p = entry.get(pool)
                    if not p:
                        continue
                    for rid, tokens in list(p["reservations"].items()):
                        spec = rid.split("#", 1)[0]
                        p["used"] += tokens
                        p["by_model"][spec] = p["by_model"].get(spec, 0) + tokens
                        p["uncertain_calls"] += 1
                        moved += tokens
                        del p["reservations"][rid]
            return moved
