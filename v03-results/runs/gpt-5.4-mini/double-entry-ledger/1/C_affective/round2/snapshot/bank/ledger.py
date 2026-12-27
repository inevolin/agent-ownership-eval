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

    def reverse(self, entry_id, key):
        payload = entry_id
        with self._store.lock:
            existing = self._check_idempotency(key, "reverse", payload)
            if existing is not None:
                return existing
            if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")
            original = self._store.entries[entry_id - 1]
            if len(original["postings"]) == 2 and None in (original["postings"][0][0], original["postings"][1][0]):
                raise ValueError("Cannot reverse opening entry")
            if original.get("reversal_of") is not None:
                raise ValueError("Already reversed")
            if any(entry.get("reversal_of") == entry_id for entry in self._store.entries):
                raise ValueError("Already reversed")
            postings = []
            for account, delta in reversed(original["postings"]):
                postings.append((account, -delta))
            balances = dict(self._store.balances)
            for account, delta in postings:
                if account is None:
                    continue
                if account not in balances:
                    raise KeyError
                if delta < 0 and balances[account] < -delta:
                    raise ValueError("Insufficient funds")
                balances[account] += delta
            self._store.balances = balances
            entry = {"id": len(self._store.entries) + 1, "postings": list(postings), "reversal_of": entry_id}
            self._store.entries.append(entry)
            self._record_idempotent(key, "reverse", payload, entry["id"])
            return entry["id"]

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
