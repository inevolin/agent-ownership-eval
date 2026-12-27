from threading import RLock

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def _check_account_exists(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _record_entry(self, postings):
        entry = {"id": len(self._store.entries) + 1, "postings": list(postings)}
        self._store.entries.append(entry)
        return entry["id"]

    def _check_idempotency(self, key, op, payload):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        if existing["op"] != op or existing["payload"] != payload:
            raise ValueError("Idempotency key reused with different operation or payload")
        return existing["entry_id"]

    def _store_idempotency(self, key, op, payload, entry_id):
        self._store.requests[key] = {"op": op, "payload": payload, "entry_id": entry_id}

    def open(self, account, initial=0):
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            validate_amount(initial, allow_zero=True)
            self._store.balances[account] = initial
            return self._record_entry([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = (source, target, amount)
            existing = self._check_idempotency(key, "transfer", payload)
            if existing is not None:
                return existing
            validate_amount(amount)
            if source == target:
                raise ValueError("Source and target must differ")
            self._check_account_exists(source)
            self._check_account_exists(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._record_entry([(source, -amount), (target, amount)])
            self._store_idempotency(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            transfers = list(transfers)
            if not transfers:
                raise ValueError("Empty batch")
            payload = tuple(transfers)
            existing = self._check_idempotency(key, "batch", payload)
            if existing is not None:
                return existing
            deltas = {}
            for source, target, amount in transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Source and target must differ")
                self._check_account_exists(source)
                self._check_account_exists(target)
                deltas.setdefault(source, 0)
                deltas.setdefault(target, 0)
                deltas[source] -= amount
                deltas[target] += amount
                if self._store.balances[source] + deltas[source] < 0:
                    raise ValueError("Insufficient funds")
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            postings = [(source, -amount) for source, target, amount in transfers] + [(target, amount) for source, target, amount in transfers]
            entry_id = self._record_entry(postings)
            self._store_idempotency(key, "batch", payload, entry_id)
            return entry_id

    def balance(self, account):
        with self._lock:
            self._check_account_exists(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
