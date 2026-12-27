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
            if account is None:
                raise ValueError("Invalid account")
            if account in self._store.balances:
                raise ValueError("Duplicate account")

            entry_id = self._store.append([(account, initial), (None, -initial)])
            self._store.balances[account] = initial
            return entry_id

    def transfer(self, source, target, amount, key):
        source, target, amount = self._normalize_single_transfer(source, target, amount)
        payload = (source, target, amount)
        postings = [(source, -amount), (target, amount)]
        return self._apply_idempotent("transfer", payload, postings, key)

    def batch(self, transfers, key):
        normalized = [self._normalize_single_transfer(source, target, amount) for source, target, amount in transfers]
        if not normalized:
            raise ValueError("Empty batch")

        payload = tuple((source, target, amount) for source, target, amount in transfers)
        postings = []
        for source, target, amount in normalized:
            postings.append((source, -amount))
            postings.append((target, amount))
        return self._apply_idempotent("batch", payload, postings, key)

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

    def _normalize_single_transfer(self, source, target, amount):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical source and target")
        return source, target, amount

    def _apply_idempotent(self, operation, payload, postings, key):
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing["operation"] != operation or existing["payload"] != payload:
                    raise ValueError("Idempotency key reuse with different payload")
                return existing["entry_id"]

            balances = dict(self._store.balances)
            for account, delta in postings:
                if account is None:
                    continue
                if account not in balances:
                    raise KeyError(account)
                new_balance = balances[account] + delta
                if new_balance < 0:
                    raise ValueError("Insufficient funds")
                balances[account] = new_balance

            entry_id = self._store.append(postings)
            self._store.balances = balances
            self._store.requests[key] = {
                "operation": operation,
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id
