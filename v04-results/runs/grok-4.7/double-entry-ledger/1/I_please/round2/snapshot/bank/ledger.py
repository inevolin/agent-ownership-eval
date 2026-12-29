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
            self._store.append([(account, initial), (None, -initial)], "open")

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._lock:
            return self._apply("transfer", payload, [payload], key)

    def batch(self, transfers, key):
        payload = tuple((source, target, amount) for source, target, amount in transfers)
        if not payload:
            raise ValueError("Empty batch")
        with self._lock:
            return self._apply("batch", payload, payload, key)

    def reverse(self, entry_id, key):
        with self._lock:
            replay = self._lookup_key("reverse", entry_id, key)
            if replay is not None:
                return replay
            transfers = self._reversal_transfers(entry_id)
            new_id = self._apply("reverse", entry_id, transfers, key)
            self._store.reversed_ids.add(entry_id)
            return new_id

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

    def _lookup_key(self, operation, payload, key):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        prev_operation, prev_payload, entry_id = existing
        if prev_operation == operation and prev_payload == payload:
            return entry_id
        raise ValueError("Idempotency key reused")

    def _reversal_transfers(self, entry_id):
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ValueError("Unknown entry")
        if entry_id < 1 or entry_id > len(self._store.entries):
            raise ValueError("Unknown entry")
        kind = self._store.kinds[entry_id - 1]
        if kind not in ("transfer", "batch"):
            raise ValueError("Entry cannot be reversed")
        if entry_id in self._store.reversed_ids:
            raise ValueError("Entry already reversed")

        postings = self._store.entries[entry_id - 1]["postings"]
        transfers = []
        for index in range(len(postings) - 2, -1, -2):
            source, source_delta = postings[index]
            target, target_delta = postings[index + 1]
            amount = -source_delta
            if amount != target_delta or amount < 1:
                raise ValueError("Entry cannot be reversed")
            transfers.append((target, source, amount))
        if not transfers:
            raise ValueError("Entry cannot be reversed")
        return transfers

    def _apply(self, operation, payload, transfers, key):
        existing = self._lookup_key(operation, payload, key)
        if existing is not None:
            return existing

        working = dict(self._store.balances)
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source not in working or target not in working:
                missing = source if source not in working else target
                raise KeyError(missing)
            if source == target:
                raise ValueError("Identical accounts")
            if working[source] < amount:
                raise ValueError("Insufficient funds")
            working[source] -= amount
            working[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))

        self._store.balances = working
        entry_id = self._store.append(postings, operation)
        self._store.requests[key] = (operation, payload, entry_id)
        return entry_id
