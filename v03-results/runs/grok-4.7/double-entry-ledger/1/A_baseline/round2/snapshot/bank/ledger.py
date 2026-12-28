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
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)], "open")

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = (source, target, amount)
            return self._apply("transfer", payload, key, [payload])

    def batch(self, transfers, key):
        with self._lock:
            payload = tuple((source, target, amount) for source, target, amount in transfers)
            return self._apply("batch", payload, key, payload)

    def balance(self, account):
        with self._lock:
            if account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def reverse(self, entry_id, key):
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing["op"] != "reverse" or existing["payload"] != entry_id:
                    raise ValueError("Idempotency key reused")
                return existing["id"]

            if (
                isinstance(entry_id, bool)
                or not isinstance(entry_id, int)
                or entry_id < 1
                or entry_id > len(self._store.entries)
            ):
                raise ValueError("Unknown entry")

            meta = self._store.meta[entry_id - 1]
            if meta["kind"] not in ("transfer", "batch") or entry_id in self._store.reversed_ids:
                raise ValueError("Entry cannot be reversed")

            reversed_transfers = tuple(
                (target, source, amount)
                for source, target, amount in reversed(meta["transfers"])
            )
            return self._apply("reverse", entry_id, key, reversed_transfers)

    def _apply(self, op, payload, key, transfers):
        existing = self._store.requests.get(key)
        if existing is not None:
            if existing["op"] != op or existing["payload"] != payload:
                raise ValueError("Idempotency key reused")
            return existing["id"]

        if not transfers:
            raise ValueError("Empty batch")

        balances = self._store.balances
        running = {}
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source not in balances or target not in balances:
                raise KeyError(source if source not in balances else target)
            if source == target:
                raise ValueError("Identical source and target")
            running[source] = running.get(source, 0) - amount
            if balances[source] + running[source] < 0:
                raise ValueError("Insufficient funds")
            running[target] = running.get(target, 0) + amount
            postings.append((source, -amount))
            postings.append((target, amount))

        for account, delta in running.items():
            balances[account] += delta
        entry_id = self._store.append(postings, op, transfers)
        if op == "reverse":
            self._store.reversed_ids.add(payload)
        self._store.requests[key] = {"op": op, "payload": payload, "id": entry_id}
        return entry_id
