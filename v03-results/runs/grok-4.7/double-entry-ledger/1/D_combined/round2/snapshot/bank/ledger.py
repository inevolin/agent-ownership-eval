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
            initial = int(initial)
            self._store.balances[account] = initial
            entry_id = self._store.append([(account, initial), (None, -initial)])
            self._store.meta[entry_id] = ("open", None)

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = _normalize_transfer(source, target, amount)
            replay = self._idempotent("transfer", payload, key)
            if replay is not None:
                return replay
            planned = self._plan((payload,))
            return self._commit("transfer", payload, key, planned, (payload,))

    def batch(self, transfers, key):
        with self._lock:
            payload = _normalize_batch(transfers)
            replay = self._idempotent("batch", payload, key)
            if replay is not None:
                return replay
            planned = self._plan(payload)
            return self._commit("batch", payload, key, planned, payload)

    def reverse(self, entry_id, key):
        with self._lock:
            payload = (entry_id,)
            replay = self._idempotent("reverse", payload, key)
            if replay is not None:
                return replay
            meta = self._meta(entry_id)
            if meta is None:
                raise ValueError("Unknown entry")
            kind, transfers = meta
            if kind not in ("transfer", "batch") or entry_id in self._store.reversed_ids:
                raise ValueError("Entry cannot be reversed")
            reversed_transfers = tuple(
                (target, source, amount) for source, target, amount in reversed(transfers)
            )
            planned = self._plan(reversed_transfers)
            entry_id_new = self._commit(
                "reverse", payload, key, planned, reversed_transfers
            )
            self._store.reversed_ids.add(entry_id)
            return entry_id_new

    def balance(self, account):
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return {
                account: balance
                for account, balance in self._store.balances.items()
                if account is not None
            }

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _idempotent(self, operation, payload, key):
        record = self._store.requests.get(key)
        if record is None:
            return None
        saved_operation, saved_payload, entry_id = record
        if saved_operation == operation and saved_payload == payload:
            return entry_id
        raise ValueError("Idempotency key reused")

    def _plan(self, transfers):
        working = dict(self._store.balances)
        postings = []
        for source, target, amount in transfers:
            if source not in working:
                raise KeyError(source)
            if target not in working:
                raise KeyError(target)
            if source == target:
                raise ValueError("Identical source and target")
            if working[source] < amount:
                raise ValueError("Insufficient funds")
            working[source] -= amount
            working[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))
        return postings, working

    def _meta(self, entry_id):
        try:
            return self._store.meta.get(entry_id)
        except TypeError as exc:
            raise ValueError("Unknown entry") from exc

    def _commit(self, operation, payload, key, planned, transfers):
        postings, working = planned
        if sum(delta for _, delta in postings) != 0:
            raise ValueError("Unbalanced postings")
        self._store.balances = working
        entry_id = self._store.append(postings)
        self._store.requests[key] = (operation, payload, entry_id)
        self._store.meta[entry_id] = (operation, transfers)
        return entry_id


def _normalize_transfer(source, target, amount):
    validate_amount(amount)
    return (source, target, int(amount))


def _normalize_batch(transfers):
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
        normalized.append(_normalize_transfer(item[0], item[1], item[2]))
    return tuple(normalized)
