from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()

    def _validate_account_exists(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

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
            request = self._store.requests.get(key)
            if request is not None:
                if request["op"] != "transfer" or request["payload"] != payload:
                    raise ValueError("Idempotency key reuse with different operation or payload")
                return request["id"]
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = {"op": "transfer", "payload": payload, "id": entry_id}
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
            request = self._store.requests.get(key)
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
            self._store.requests[key] = {"op": "batch", "payload": payload, "id": entry_id}
            return entry_id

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
