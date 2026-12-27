from threading import RLock

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def _validate_account_exists(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _check_idempotency(self, key, operation, payload):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        if existing[0] != operation or existing[1] != payload:
            raise ValueError("Idempotency key already used")
        return existing[2]

    def _record_request(self, key, operation, payload, entry_id):
        self._store.requests[key] = (operation, payload, entry_id)

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            entry_id = self._store.append([(account, initial), (None, -initial)])
            return entry_id

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        if source == target:
            raise ValueError("Source and target must differ")
        payload = (source, target, amount)
        with self._lock:
            entry_id = self._check_idempotency(key, "transfer", payload)
            if entry_id is not None:
                return entry_id
            self._validate_account_exists(source)
            self._validate_account_exists(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._record_request(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        transfers = list(transfers)
        if not transfers:
            raise ValueError("Empty batch")
        payload = tuple(transfers)
        with self._lock:
            entry_id = self._check_idempotency(key, "batch", payload)
            if entry_id is not None:
                return entry_id
            self._validate_batch(transfers)
            deltas = {}
            postings = []
            for source, target, amount in transfers:
                if source == target:
                    raise ValueError("Source and target must differ")
                validate_amount(amount)
                self._validate_account_exists(source)
                self._validate_account_exists(target)
                source_balance = self._store.balances[source] + deltas.get(source, 0)
                if source_balance < amount:
                    raise ValueError("Insufficient funds")
                deltas[source] = deltas.get(source, 0) - amount
                deltas[target] = deltas.get(target, 0) + amount
                postings.append((source, -amount))
                postings.append((target, amount))
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            entry_id = self._store.append(postings)
            self._record_request(key, "batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            payload = entry_id
            existing = self._check_idempotency(key, "reverse", payload)
            if existing is not None:
                return existing
            if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry")
            entry = self._store.entries[entry_id - 1]
            if not entry["postings"]:
                raise ValueError("Unknown entry")
            if entry["postings"][0][0] is None:
                raise ValueError("Opening entries cannot be reversed")
            reversed_postings = []
            seen = {}
            for account, delta in reversed(entry["postings"]):
                reversed_postings.append((account, -delta))
                if account is not None:
                    seen[account] = seen.get(account, 0) - delta
            for account, delta in seen.items():
                self._validate_account_exists(account)
                if self._store.balances[account] + delta < 0:
                    raise ValueError("Insufficient funds")
            for account, delta in seen.items():
                self._store.balances[account] += delta
            new_id = self._store.append(reversed_postings)
            self._record_request(key, "reverse", payload, new_id)
            return new_id

    def _validate_batch(self, transfers):
        for transfer in transfers:
            if len(transfer) != 3:
                raise ValueError("Invalid transfer")

    def balance(self, account):
        with self._lock:
            self._validate_account_exists(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
