from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()

    def _record_idempotent(self, key, op, payload, entry_id):
        self._store.requests[key] = (op, payload, entry_id)
        return entry_id

    def _check_idempotency(self, key, op, payload):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        if existing[:2] != (op, payload):
            raise ValueError("Idempotency key reuse")
        return existing[2]

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._store.lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            return self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        payload = (source, target, amount)
        with self._store.lock:
            existing = self._check_idempotency(key, "transfer", payload)
            if existing is not None:
                return existing
            if source not in self._store.balances or target not in self._store.balances:
                raise KeyError
            if source == target:
                raise ValueError("Source and target must differ")
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._record_idempotent(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        transfers = tuple(transfers)
        if not transfers:
            raise ValueError("Empty batch")
        for source, target, amount in transfers:
            validate_amount(amount)
        payload = transfers
        with self._store.lock:
            existing = self._check_idempotency(key, "batch", payload)
            if existing is not None:
                return existing
            snapshot = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                if source not in snapshot or target not in snapshot:
                    raise KeyError
                if source == target:
                    raise ValueError("Source and target must differ")
                if snapshot[source] < amount:
                    raise ValueError("Insufficient funds")
                snapshot[source] -= amount
                snapshot[target] += amount
                postings.extend([(source, -amount), (target, amount)])
            self._store.balances = snapshot
            entry_id = self._store.append(postings)
            self._record_idempotent(key, "batch", payload, entry_id)
            return entry_id

    def balance(self, account):
        with self._store.lock:
            if account is None:
                raise KeyError
            return self._store.balances[account]

    def snapshot(self):
        with self._store.lock:
            return dict(self._store.balances)

    def journal(self):
        with self._store.lock:
            return [copy_entry(entry) for entry in self._store.entries]
