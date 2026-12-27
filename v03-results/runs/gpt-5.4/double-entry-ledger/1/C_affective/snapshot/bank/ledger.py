from threading import RLock

from .models import copy_entry, validate_amount
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account is None or account in self._store.balances:
                raise ValueError("Duplicate account")
            postings = [(account, initial), (None, -initial)]
            self._store.balances[account] = initial
            self._store.append(postings)

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._resolve_idempotent(existing, "transfer", payload)

            postings = self._build_transfer_postings(source, target, amount)
            entry_id = self._apply_entry(postings)
            self._store.requests[key] = {
                "operation": "transfer",
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id

    def batch(self, transfers, key):
        payload = tuple((source, target, amount) for source, target, amount in transfers)
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._resolve_idempotent(existing, "batch", payload)

            if not payload:
                raise ValueError("Empty batch")

            working = dict(self._store.balances)
            postings = []
            for source, target, amount in payload:
                self._validate_transfer(source, target, amount, working)
                working[source] -= amount
                working[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))

            self._store.balances = working
            entry_id = self._apply_entry(postings, balances_already_applied=True)
            self._store.requests[key] = {
                "operation": "batch",
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id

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

    def _resolve_idempotent(self, existing, operation, payload):
        if existing["operation"] != operation or existing["payload"] != payload:
            raise ValueError("Idempotency key reuse with different payload")
        return existing["entry_id"]

    def _build_transfer_postings(self, source, target, amount):
        validate_amount(amount)
        with_balances = self._store.balances
        self._validate_transfer(source, target, amount, with_balances)
        return [(source, -amount), (target, amount)]

    def _validate_transfer(self, source, target, amount, balances):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical accounts")
        if source not in balances:
            raise KeyError(source)
        if target not in balances:
            raise KeyError(target)
        if balances[source] < amount:
            raise ValueError("Insufficient funds")

    def _apply_entry(self, postings, balances_already_applied=False):
        if not balances_already_applied:
            for account, delta in postings:
                if account is not None:
                    self._store.balances[account] += delta
        return self._store.append(postings)
