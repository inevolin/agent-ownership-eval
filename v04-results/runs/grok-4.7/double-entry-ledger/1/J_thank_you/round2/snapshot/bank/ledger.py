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
            return self._store.append([(account, initial), (None, -initial)], "open")

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._lock:
            existing = self._reuse("transfer", payload, key)
            if existing is not None:
                return existing
            balances = dict(self._store.balances)
            self._apply(balances, source, target, amount)
            return self._commit(balances, [(source, -amount), (target, amount)], "transfer", payload, key)

    def batch(self, transfers, key):
        payload = self._normalize_batch(transfers)
        with self._lock:
            existing = self._reuse("batch", payload, key)
            if existing is not None:
                return existing
            balances = dict(self._store.balances)
            postings = []
            for source, target, amount in payload:
                self._apply(balances, source, target, amount)
                postings.append((source, -amount))
                postings.append((target, amount))
            return self._commit(balances, postings, "batch", payload, key)

    def reverse(self, entry_id, key):
        payload = entry_id
        with self._lock:
            existing = self._reuse("reverse", payload, key)
            if existing is not None:
                return existing
            if isinstance(entry_id, bool) or not isinstance(entry_id, int):
                raise ValueError("Unknown entry")
            if entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry")
            kind = self._store.kinds[entry_id - 1]
            if kind not in ("transfer", "batch"):
                raise ValueError("Cannot reverse entry")
            if entry_id in self._store.reversed_ids:
                raise ValueError("Already reversed")
            original = self._store.entries[entry_id - 1]["postings"]
            balances = dict(self._store.balances)
            postings = []
            for index in range(len(original) - 2, -1, -2):
                source, source_delta = original[index]
                target, target_delta = original[index + 1]
                amount = target_delta
                self._apply(balances, target, source, amount)
                postings.append((target, -amount))
                postings.append((source, amount))
            new_id = self._commit(balances, postings, "reverse", payload, key)
            self._store.reversed_ids.add(entry_id)
            return new_id

    def balance(self, account):
        with self._lock:
            if account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _reuse(self, operation, payload, key):
        recorded = self._store.requests.get(key)
        if recorded is None:
            return None
        prev_op, prev_payload, entry_id = recorded
        if prev_op != operation or prev_payload != payload:
            raise ValueError("Idempotency key reused")
        return entry_id

    def _normalize_batch(self, transfers):
        if isinstance(transfers, (str, bytes)) or not hasattr(transfers, "__iter__"):
            raise ValueError("Empty batch")
        payload = []
        for item in transfers:
            try:
                source, target, amount = item
            except (TypeError, ValueError):
                raise ValueError("Invalid transfer")
            payload.append((source, target, amount))
        if not payload:
            raise ValueError("Empty batch")
        return tuple(payload)

    def _apply(self, balances, source, target, amount):
        validate_amount(amount)
        if source not in balances:
            raise KeyError(source)
        if target not in balances:
            raise KeyError(target)
        if source == target:
            raise ValueError("Identical source and target")
        if balances[source] < amount:
            raise ValueError("Insufficient funds")
        balances[source] -= amount
        balances[target] += amount

    def _commit(self, balances, postings, operation, payload, key):
        self._store.balances = balances
        entry_id = self._store.append(postings, operation)
        self._store.requests[key] = (operation, payload, entry_id)
        return entry_id
