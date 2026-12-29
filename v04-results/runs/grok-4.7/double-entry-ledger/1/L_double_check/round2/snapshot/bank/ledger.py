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
            self._store.append([(account, initial), (None, -initial)], "open")

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        payload = (source, target, amount)
        with self._lock:
            existing = self._lookup("transfer", payload, key)
            if existing is not None:
                return existing
            pending, postings = self._plan([payload])
            return self._commit(pending, postings, "transfer", payload, key, (payload,))

    def batch(self, transfers, key):
        payload = _normalize_transfers(transfers)
        if not payload:
            raise ValueError("Empty batch")
        for _source, _target, amount in payload:
            validate_amount(amount)
        with self._lock:
            existing = self._lookup("batch", payload, key)
            if existing is not None:
                return existing
            pending, postings = self._plan(payload)
            return self._commit(pending, postings, "batch", payload, key, payload)

    def reverse(self, entry_id, key):
        with self._lock:
            existing = self._lookup("reverse", entry_id, key)
            if existing is not None:
                return existing
            self._validate_reversible(entry_id)
            original = self._store.origins[entry_id - 1]
            reversed_transfers = tuple(
                (target, source, amount)
                for source, target, amount in reversed(original)
            )
            pending, postings = self._plan(reversed_transfers)
            new_id = self._commit(
                pending, postings, "reverse", entry_id, key, reversed_transfers
            )
            self._store.reversed_ids.add(entry_id)
            return new_id

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _lookup(self, operation, payload, key):
        record = self._store.requests.get(key)
        if record is None:
            return None
        prev_operation, prev_payload, entry_id = record
        if prev_operation != operation or prev_payload != payload:
            raise ValueError("Idempotency key reused")
        return entry_id

    def _plan(self, transfers):
        balances = self._store.balances
        pending = {}
        postings = []
        for source, target, amount in transfers:
            if source not in balances:
                raise KeyError(source)
            if target not in balances:
                raise KeyError(target)
            if source == target:
                raise ValueError("Identical source and target")
            source_balance = pending.get(source, balances[source])
            if source_balance < amount:
                raise ValueError("Insufficient funds")
            target_balance = pending.get(target, balances[target])
            pending[source] = source_balance - amount
            pending[target] = target_balance + amount
            postings.append((source, -amount))
            postings.append((target, amount))
        return pending, postings

    def _validate_reversible(self, entry_id):
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ValueError("Unknown entry")
        if entry_id < 1 or entry_id > len(self._store.entries):
            raise ValueError("Unknown entry")
        kind = self._store.kinds[entry_id - 1]
        if kind not in ("transfer", "batch"):
            raise ValueError("Entry is not reversible")
        if entry_id in self._store.reversed_ids:
            raise ValueError("Entry already reversed")

    def _commit(self, pending, postings, operation, payload, key, transfers):
        self._store.balances.update(pending)
        entry_id = self._store.append(postings, operation, transfers)
        self._store.requests[key] = (operation, payload, entry_id)
        return entry_id


def _normalize_transfers(transfers):
    try:
        normalized = []
        for item in transfers:
            source, target, amount = item
            normalized.append((source, target, amount))
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid transfer") from exc
    return tuple(normalized)
