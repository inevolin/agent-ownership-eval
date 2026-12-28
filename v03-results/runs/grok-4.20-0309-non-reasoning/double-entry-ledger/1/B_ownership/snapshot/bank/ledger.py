import threading
from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account is None or account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        operation = "transfer"
        payload = (source, target, amount)
        with self._lock:
            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != operation or prev_payload != payload:
                    raise ValueError(
                        "Idempotency key reused with different operation or payload"
                    )
                return entry_id
            if source not in self._store.balances:
                raise KeyError(source)
            if target not in self._store.balances:
                raise KeyError(target)
            if source == target:
                raise ValueError("Source and target must be different")
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = (operation, payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        if not transfers:
            raise ValueError("Empty batch")
        operation = "batch"
        payload = tuple((s, t, a) for s, t, a in transfers)
        with self._lock:
            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != operation or prev_payload != payload:
                    raise ValueError(
                        "Idempotency key reused with different operation or payload"
                    )
                return entry_id
            temp_balances = dict(self._store.balances)
            postings = []
            for transfer in transfers:
                source, target, amount = transfer
                validate_amount(amount)
                if source not in temp_balances:
                    raise KeyError(source)
                if target not in temp_balances:
                    raise KeyError(target)
                if source == target:
                    raise ValueError("Source and target must be different")
                if temp_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                temp_balances[source] -= amount
                temp_balances[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            self._store.balances.update(temp_balances)
            entry_id = self._store.append(postings)
            self._store.requests[key] = (operation, payload, entry_id)
            return entry_id

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
