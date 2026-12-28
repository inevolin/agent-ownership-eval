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

    def reverse(self, entry_id, key):
        operation = "reverse"
        payload = entry_id
        with self._lock:
            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != operation or prev_payload != payload:
                    raise ValueError(
                        "Idempotency key reused with different operation or payload"
                    )
                return entry_id
            if (
                isinstance(entry_id, bool)
                or not isinstance(entry_id, int)
                or entry_id < 1
                or entry_id > len(self._store.entries)
            ):
                raise ValueError("Unknown entry")
            entry = self._store.entries[entry_id - 1]
            if entry_id in self._store.reversals:
                raise ValueError("Cannot reverse reversal entry")
            if entry_id in self._store.reversed:
                raise ValueError("Entry already reversed")
            if any(acct is None for acct, _ in entry["postings"]):
                raise ValueError("Cannot reverse opening entry")
            rev_postings = [
                (acct, -delta)
                for acct, delta in reversed(entry["postings"])
            ]
            temp_balances = dict(self._store.balances)
            for acct, delta in rev_postings:
                if acct not in temp_balances:
                    raise KeyError(acct)
                if delta < 0 and temp_balances[acct] < -delta:
                    raise ValueError("Insufficient funds")
                temp_balances[acct] += delta
            self._store.balances.update(temp_balances)
            reversal_id = self._store.append(rev_postings)
            self._store.reversed.add(entry_id)
            self._store.reversals.add(reversal_id)
            self._store.requests[key] = (operation, payload, reversal_id)
            return reversal_id

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
