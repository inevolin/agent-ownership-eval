from threading import Lock

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = Lock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def _lookup_request(self, key):
        return self._store.requests.get(key)

    def _record_request(self, key, payload, entry_id):
        self._store.requests[key] = payload + (entry_id,)

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        with self._lock:
            payload = ("transfer", source, target, amount)
            request = self._lookup_request(key)
            if request is not None:
                if request[:4] != payload:
                    raise ValueError("Duplicate key")
                return request[4]
            if source == target:
                raise ValueError("Invalid transfer")
            if source not in self._store.balances or target not in self._store.balances:
                raise KeyError
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._record_request(key, payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        transfers = list(transfers)
        if not transfers:
            raise ValueError("Invalid batch")
        with self._lock:
            payload = ("batch", tuple(transfers))
            request = self._lookup_request(key)
            if request is not None:
                if request[:2] != payload:
                    raise ValueError("Duplicate key")
                return request[2]
            balances = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Invalid transfer")
                if source not in balances or target not in balances:
                    raise KeyError
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                balances[source] -= amount
                balances[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            self._store.balances = balances
            entry_id = self._store.append(postings)
            self._record_request(key, payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            payload = ("reverse", entry_id)
            request = self._lookup_request(key)
            if request is not None:
                if request[:2] != payload:
                    raise ValueError("Duplicate key")
                return request[2]

            if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id < 1:
                raise ValueError("Invalid entry")
            if entry_id > len(self._store.entries):
                raise ValueError("Invalid entry")

            original = self._store.entries[entry_id - 1]
            if original.get("reversal_of") is not None:
                raise ValueError("Invalid entry")
            if len(original["postings"]) == 2 and original["postings"][1][0] is None and original["postings"][0][1] > 0:
                raise ValueError("Invalid entry")

            postings = original["postings"]
            reversed_postings = []
            for account, delta in reversed(postings):
                if account is None:
                    continue
                reversed_postings.append((account, -delta))

            balances = dict(self._store.balances)
            for account, delta in reversed_postings:
                if account not in balances:
                    raise KeyError
                if delta < 0 and balances[account] < -delta:
                    raise ValueError("Insufficient funds")
                balances[account] += delta

            self._store.balances = balances
            entry_id_new = self._store.append(reversed_postings)
            self._store.entries[entry_id_new - 1]["reversal_of"] = entry_id
            self._record_request(key, payload, entry_id_new)
            return entry_id_new

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
