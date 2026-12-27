from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()

    def _validate_account_exists(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _get_request(self, key):
        return self._store.requests.get(key)

    def _record_request(self, key, op, payload, entry_id):
        self._store.requests[key] = {"op": op, "payload": payload, "id": entry_id}

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._store.lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        if source == target:
            raise ValueError("Source and target must differ")
        payload = (source, target, amount)
        with self._store.lock:
            self._validate_account_exists(source)
            self._validate_account_exists(target)
            request = self._get_request(key)
            if request is not None:
                if request["op"] != "transfer" or request["payload"] != payload:
                    raise ValueError("Idempotency key reuse with different operation or payload")
                return request["id"]
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._record_request(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        transfers = list(transfers)
        if not transfers:
            raise ValueError("Empty batch")
        for source, target, amount in transfers:
            validate_amount(amount)
            if source == target:
                raise ValueError("Source and target must differ")
        payload = tuple(transfers)
        with self._store.lock:
            request = self._get_request(key)
            if request is not None:
                if request["op"] != "batch" or request["payload"] != payload:
                    raise ValueError("Idempotency key reuse with different operation or payload")
                return request["id"]
            deltas = {}
            for source, target, amount in transfers:
                self._validate_account_exists(source)
                self._validate_account_exists(target)
                deltas[source] = deltas.get(source, 0) - amount
                deltas[target] = deltas.get(target, 0) + amount
                if self._store.balances[source] + deltas[source] < 0:
                    raise ValueError("Insufficient funds")
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            postings = []
            for source, target, amount in transfers:
                postings.append((source, -amount))
                postings.append((target, amount))
            entry_id = self._store.append(postings)
            self._record_request(key, "batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        validate_amount(entry_id)
        with self._store.lock:
            if entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")
            original = self._store.entries[entry_id - 1]
            if any(account is None for account, _ in original["postings"]):
                raise ValueError("Cannot reverse opening entry")
            request = self._get_request(key)
            payload = (entry_id,)
            if request is not None:
                if request["op"] != "reverse" or request["payload"] != payload:
                    raise ValueError("Idempotency key reuse with different operation or payload")
                return request["id"]
            if any(entry.get("reversal_of") == entry_id for entry in self._store.entries):
                raise ValueError("Entry already reversed")
            reversed_postings = []
            for account, delta in reversed(original["postings"]):
                if account is None:
                    raise ValueError("Cannot reverse opening entry")
                reversed_postings.append((account, -delta))
            deltas = {}
            for account, delta in reversed_postings:
                deltas[account] = deltas.get(account, 0) + delta
                if self._store.balances[account] + deltas[account] < 0:
                    raise ValueError("Insufficient funds")
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            entry = {"id": len(self._store.entries) + 1, "postings": list(reversed_postings), "reversal_of": entry_id}
            self._store.entries.append(entry)
            self._record_request(key, "reverse", payload, entry["id"])
            return entry["id"]

    def balance(self, account):
        with self._store.lock:
            self._validate_account_exists(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._store.lock:
            return dict(self._store.balances)

    def journal(self):
        with self._store.lock:
            return [copy_entry(entry) for entry in self._store.entries]
