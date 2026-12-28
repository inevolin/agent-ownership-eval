from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()

    def open(self, account, initial=0):
        with self._store.lock:
            if account is None:
                raise ValueError("Invalid account")
            validate_amount(initial, allow_zero=True)
            if account in self._store.balances:
                raise ValueError("Account exists")
            self._store.balances[account] = initial
            return self._store.append(
                [(account, initial), (None, -initial)],
                {"kind": "open", "transfers": (), "reversed": False},
            )

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._store.lock:
            return self._commit("transfer", payload, key, [payload])

    def batch(self, transfers, key):
        normalized = _normalize_batch(transfers)
        with self._store.lock:
            return self._commit("batch", normalized, key, normalized)

    def reverse(self, entry_id, key):
        with self._store.lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                prev_op, prev_payload, prev_id = existing
                if prev_op != "reverse" or prev_payload != entry_id:
                    raise ValueError("Idempotency key conflict")
                return prev_id

            if (
                isinstance(entry_id, bool)
                or not isinstance(entry_id, int)
                or entry_id < 1
                or entry_id > len(self._store.entries)
            ):
                raise ValueError("Invalid entry")
            meta = self._store.meta[entry_id - 1]
            if meta["kind"] not in ("transfer", "batch") or meta["reversed"]:
                raise ValueError("Entry cannot be reversed")

            transfers = tuple(
                (target, source, amount)
                for source, target, amount in reversed(meta["transfers"])
            )
            new_id = self._commit("reverse", entry_id, key, transfers)
            meta["reversed"] = True
            return new_id

    def balance(self, account):
        with self._store.lock:
            if account is None:
                raise KeyError(None)
            return self._store.balances[account]

    def snapshot(self):
        with self._store.lock:
            return dict(self._store.balances)

    def journal(self):
        with self._store.lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _commit(self, operation, payload, key, transfers):
        existing = self._store.requests.get(key)
        if existing is not None:
            prev_op, prev_payload, entry_id = existing
            if prev_op != operation or prev_payload != payload:
                raise ValueError("Idempotency key conflict")
            return entry_id

        working = dict(self._store.balances)
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source not in working:
                raise KeyError(source)
            if target not in working:
                raise KeyError(target)
            if source == target:
                raise ValueError("Identical accounts")
            if working[source] < amount:
                raise ValueError("Insufficient funds")
            working[source] -= amount
            working[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))

        self._store.balances = working
        entry_id = self._store.append(
            postings,
            {"kind": operation, "transfers": tuple(transfers), "reversed": False},
        )
        self._store.requests[key] = (operation, payload, entry_id)
        return entry_id


def _normalize_batch(transfers):
    if isinstance(transfers, (str, bytes)) or not isinstance(transfers, (list, tuple)):
        raise ValueError("Invalid batch")
    if len(transfers) == 0:
        raise ValueError("Invalid batch")
    normalized = []
    for item in transfers:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            raise ValueError("Invalid batch")
        source, target, amount = item
        normalized.append((source, target, amount))
    return tuple(normalized)
