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
            entry_id = self._store.append([(account, initial), (None, -initial)])
            self._store.meta[entry_id] = {"kind": "open"}

    def transfer(self, source, target, amount, key):
        self._validate_transfer(source, target, amount)
        payload = ("transfer", (source, target, amount))
        with self._lock:
            replay = self._replay(key, payload)
            if replay is not None:
                return replay
            self._require_account(source)
            self._require_account(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            postings = self._apply_transfers([(source, target, amount)])
            entry_id = self._store.append(postings)
            self._store.meta[entry_id] = {
                "kind": "transfer",
                "transfers": ((source, target, amount),),
            }
            self._store.requests[key] = (payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        normalized = self._normalize_batch(transfers)
        payload = ("batch", normalized)
        with self._lock:
            replay = self._replay(key, payload)
            if replay is not None:
                return replay
            postings = self._apply_transfers(normalized)
            entry_id = self._store.append(postings)
            self._store.meta[entry_id] = {"kind": "batch", "transfers": normalized}
            self._store.requests[key] = (payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        payload = ("reverse", entry_id)
        with self._lock:
            replay = self._replay(key, payload)
            if replay is not None:
                return replay
            transfers = self._reversal_transfers(entry_id)
            postings = self._apply_transfers(transfers)
            new_id = self._store.append(postings)
            self._store.meta[new_id] = {"kind": "reverse", "transfers": transfers}
            self._store.reversed_ids.add(entry_id)
            self._store.requests[key] = (payload, new_id)
            return new_id

    def balance(self, account):
        if account is None:
            raise KeyError(account)
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _replay(self, key, payload):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        stored_payload, entry_id = existing
        if stored_payload != payload:
            raise ValueError("Idempotency key reused")
        return entry_id

    def _require_account(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _apply_transfers(self, transfers):
        working = dict(self._store.balances)
        postings = []
        for source, target, amount in transfers:
            if source not in working:
                raise KeyError(source)
            if target not in working:
                raise KeyError(target)
            if working[source] < amount:
                raise ValueError("Insufficient funds")
            working[source] -= amount
            working[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))
        self._store.balances = working
        return postings

    def _reversal_transfers(self, entry_id):
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ValueError("Unknown entry")
        if entry_id < 1 or entry_id > len(self._store.entries):
            raise ValueError("Unknown entry")
        meta = self._store.meta[entry_id]
        if meta["kind"] not in ("transfer", "batch") or entry_id in self._store.reversed_ids:
            raise ValueError("Entry cannot be reversed")
        return tuple(
            (target, source, amount)
            for source, target, amount in reversed(meta["transfers"])
        )

    @staticmethod
    def _validate_transfer(source, target, amount):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical accounts")

    def _normalize_batch(self, transfers):
        try:
            items = list(transfers)
        except TypeError as exc:
            raise ValueError("Invalid batch") from exc
        if not items:
            raise ValueError("Empty batch")
        normalized = []
        for item in items:
            if not isinstance(item, (tuple, list)) or len(item) != 3:
                raise ValueError("Invalid transfer")
            source, target, amount = item
            self._validate_transfer(source, target, amount)
            normalized.append((source, target, amount))
        return tuple(normalized)
