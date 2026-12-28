import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account is None:
                raise ValueError("Invalid account")
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = (source, target, amount)
            existing = self._existing("transfer", payload, key)
            if existing is not None:
                return existing
            return self._commit("transfer", payload, key, [(source, target, amount)])

    def batch(self, transfers, key):
        with self._lock:
            payload = self._normalize(transfers)
            if not payload:
                raise ValueError("Empty batch")
            existing = self._existing("batch", payload, key)
            if existing is not None:
                return existing
            return self._commit("batch", payload, key, payload)

    def balance(self, account):
        with self._lock:
            if account is None:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _existing(self, op, payload, key):
        record = self._store.requests.get(key)
        if record is None:
            return None
        prev_op, prev_payload, entry_id = record
        if prev_op != op or prev_payload != payload:
            raise ValueError("Idempotency key conflict")
        return entry_id

    def _normalize(self, transfers):
        normalized = []
        for item in transfers:
            if not isinstance(item, (tuple, list)) or len(item) != 3:
                raise ValueError("Invalid batch")
            source, target, amount = item
            normalized.append((source, target, amount))
        return tuple(normalized)

    def _commit(self, op, payload, key, transfers):
        balances = self._store.balances
        deltas = {}
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source not in balances:
                raise KeyError(source)
            if target not in balances:
                raise KeyError(target)
            if source == target:
                raise ValueError("Identical source and target")
            available = balances[source] + deltas.get(source, 0)
            if available < amount:
                raise ValueError("Insufficient funds")
            deltas[source] = deltas.get(source, 0) - amount
            deltas[target] = deltas.get(target, 0) + amount
            postings.append((source, -amount))
            postings.append((target, amount))
        for account, delta in deltas.items():
            balances[account] += delta
        entry_id = self._store.append(postings)
        self._store.requests[key] = (op, payload, entry_id)
        return entry_id
