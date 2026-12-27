from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._store.lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._store.lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._replay_request(existing, "transfer", payload)

            working = dict(self._store.balances)
            postings = self._validated_transfer_postings(source, target, amount, working)
            entry_id = self._apply_entry(postings)
            self._store.requests[key] = {
                "operation": "transfer",
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id

    def batch(self, transfers, key):
        payload = tuple((source, target, amount) for source, target, amount in transfers)
        if not payload:
            raise ValueError("Empty batch")

        with self._store.lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                return self._replay_request(existing, "batch", payload)

            working = dict(self._store.balances)
            postings = []
            for source, target, amount in payload:
                postings.extend(self._validated_transfer_postings(source, target, amount, working))

            entry_id = self._apply_entry(postings)
            self._store.requests[key] = {
                "operation": "batch",
                "payload": payload,
                "entry_id": entry_id,
            }
            return entry_id

    def balance(self, account):
        with self._store.lock:
            if account is None:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._store.lock:
            return self._store.snapshot_balances()

    def journal(self):
        with self._store.lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _replay_request(self, existing, operation, payload):
        if existing["operation"] != operation or existing["payload"] != payload:
            raise ValueError("Idempotency key reuse with different payload")
        return existing["entry_id"]

    def _validated_transfer_postings(self, source, target, amount, balances):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical source and target")
        if source not in balances:
            raise KeyError(source)
        if target not in balances:
            raise KeyError(target)
        if balances[source] < amount:
            raise ValueError("Insufficient funds")
        balances[source] -= amount
        balances[target] += amount
        return [(source, -amount), (target, amount)]

    def _apply_entry(self, postings):
        for account, delta in postings:
            if account is not None:
                self._store.balances[account] += delta
        return self._store.append(postings)
