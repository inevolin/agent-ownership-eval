import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        if account is None:
            raise ValueError("Invalid account")
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)], "open", None)

    def transfer(self, source, target, amount, key):
        with self._lock:
            return self._commit("transfer", [(source, target, amount)], key)

    def batch(self, transfers, key):
        ops = _normalize_batch(transfers)
        with self._lock:
            return self._commit("batch", ops, key)

    def reverse(self, entry_id, key):
        with self._lock:
            return self._reverse(entry_id, key)

    def balance(self, account):
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _commit(self, operation, ops, key):
        self._validate_ops(ops)
        fingerprint = (operation, tuple(ops))
        existing = self._store.requests.get(key)
        if existing is not None:
            stored_fingerprint, entry_id = existing
            if stored_fingerprint != fingerprint:
                raise ValueError("Idempotency key reuse")
            return entry_id
        self._ensure_funds(ops)
        postings = []
        for source, target, amount in ops:
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))
        entry_id = self._store.append(postings, operation, list(ops))
        self._store.requests[key] = (fingerprint, entry_id)
        return entry_id

    def _reverse(self, entry_id, key):
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ValueError("Invalid entry")
        fingerprint = ("reverse", entry_id)
        existing = self._store.requests.get(key)
        if existing is not None:
            stored_fingerprint, stored_id = existing
            if stored_fingerprint != fingerprint:
                raise ValueError("Idempotency key reuse")
            return stored_id
        if entry_id < 1 or entry_id > len(self._store.entries):
            raise ValueError("Invalid entry")
        kind = self._store.kinds[entry_id - 1]
        if kind not in ("transfer", "batch"):
            raise ValueError("Invalid entry")
        if entry_id in self._store.reversed:
            raise ValueError("Already reversed")
        ops = [
            (target, source, amount)
            for source, target, amount in reversed(self._store.ops[entry_id - 1])
        ]
        self._validate_ops(ops)
        self._ensure_funds(ops)
        postings = []
        for source, target, amount in ops:
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))
        new_id = self._store.append(postings, "reverse", ops)
        self._store.reversed.add(entry_id)
        self._store.requests[key] = (fingerprint, new_id)
        return new_id

    def _validate_ops(self, ops):
        for source, target, amount in ops:
            validate_amount(amount)
            if source not in self._store.balances:
                raise KeyError(source)
            if target not in self._store.balances:
                raise KeyError(target)
            if source == target:
                raise ValueError("Identical accounts")

    def _ensure_funds(self, ops):
        running = {}
        balances = self._store.balances
        for source, target, amount in ops:
            available = running.get(source, balances[source])
            available -= amount
            if available < 0:
                raise ValueError("Insufficient funds")
            running[source] = available
            running[target] = running.get(target, balances[target]) + amount


def _normalize_batch(transfers):
    if transfers is None or isinstance(transfers, (str, bytes)):
        raise ValueError("Invalid batch")
    try:
        items = list(transfers)
    except TypeError:
        raise ValueError("Invalid batch") from None
    if not items:
        raise ValueError("Invalid batch")
    ops = []
    for item in items:
        if item is None or isinstance(item, (str, bytes)) or isinstance(item, dict):
            raise ValueError("Invalid transfer")
        try:
            source, target, amount = item
        except (TypeError, ValueError):
            raise ValueError("Invalid transfer") from None
        ops.append((source, target, amount))
    return ops
