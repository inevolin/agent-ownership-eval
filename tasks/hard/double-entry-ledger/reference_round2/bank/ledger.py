import threading
from .models import validate_amount, copy_entry
from .storage import Storage

class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.RLock()
        self._reversible = {}
        self._reversed = set()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        if account is None:
            raise ValueError("Reserved account")
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Account already exists")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        return self._apply("transfer", [(source, target, amount)], key)

    def batch(self, transfers, key):
        return self._apply("batch", list(transfers), key)

    def _apply(self, kind, transfers, key):
        payload = (kind, tuple(tuple(t) for t in transfers))
        with self._lock:
            previous = self._store.requests.get(key)
            if previous is not None:
                if previous[0] != payload:
                    raise ValueError("Idempotency key conflict")
                return previous[1]
            if not transfers:
                raise ValueError("Empty batch")
            balances = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                validate_amount(amount)
                if source not in balances:
                    raise KeyError(source)
                if target not in balances:
                    raise KeyError(target)
                if source == target:
                    raise ValueError("Source and target are identical")
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                balances[source] -= amount
                balances[target] += amount
                postings.extend([(source, -amount), (target, amount)])
            entry_id = self._store.append(postings)
            self._store.balances = balances
            self._store.requests[key] = (payload, entry_id)
            self._reversible[entry_id] = list(payload[1])
            return entry_id

    def reverse(self, entry_id, key):
        payload = ("reverse", entry_id)
        with self._lock:
            previous = self._store.requests.get(key)
            if previous is not None:
                if previous[0] != payload:
                    raise ValueError("Idempotency key conflict")
                return previous[1]
            if entry_id not in self._reversible or entry_id in self._reversed:
                raise ValueError("Entry cannot be reversed")
            balances = dict(self._store.balances)
            postings = []
            for source, target, amount in reversed(self._reversible[entry_id]):
                if balances[target] < amount:
                    raise ValueError("Insufficient funds")
                balances[target] -= amount
                balances[source] += amount
                postings.extend([(target, -amount), (source, amount)])
            new_id = self._store.append(postings)
            self._store.balances = balances
            self._store.requests[key] = (payload, new_id)
            self._reversed.add(entry_id)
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
