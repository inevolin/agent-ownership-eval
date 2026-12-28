from threading import Lock
from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = Lock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account in self._store.balances or account is None:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        with self._lock:
            if key in self._store.requests:
                stored_id, stored_op, stored_pay = self._store.requests[key]
                if stored_op == "transfer" and stored_pay == (source, target, amount):
                    return stored_id
                raise ValueError("Idempotency key reused with different operation or payload")
            validate_amount(amount)
            if source == target:
                raise ValueError("source and target must be different")
            if source not in self._store.balances:
                raise KeyError(source)
            if target not in self._store.balances:
                raise KeyError(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = (entry_id, "transfer", (source, target, amount))
            return entry_id

    def batch(self, transfers, key):
        if not transfers:
            raise ValueError("An empty batch is invalid.")
        with self._lock:
            if key in self._store.requests:
                stored_id, stored_op, stored_pay = self._store.requests[key]
                if stored_op == "batch" and stored_pay == tuple(transfers):
                    return stored_id
                raise ValueError("Idempotency key reused with different operation or payload")
            simulated = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("source and target must be different")
                if source not in simulated:
                    raise KeyError(source)
                if target not in simulated:
                    raise KeyError(target)
                if simulated[source] < amount:
                    raise ValueError("Insufficient funds")
                simulated[source] -= amount
                simulated[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            self._store.balances.update(simulated)
            entry_id = self._store.append(postings)
            self._store.requests[key] = (entry_id, "batch", tuple(transfers))
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            if key in self._store.requests:
                stored_id, stored_op, stored_pay = self._store.requests[key]
                if stored_op == "reverse" and stored_pay == entry_id:
                    return stored_id
                raise ValueError("Idempotency key reused with different operation or payload")
            if not isinstance(entry_id, int) or entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")
            entry = self._store.entries[entry_id - 1]
            if any(account is None for account, _ in entry["postings"]):
                raise ValueError("Cannot reverse opening entry")
            if entry_id in self._store.reversal_entries:
                raise ValueError("Cannot reverse reversal entry")
            if entry_id in self._store.reversed:
                raise ValueError("Entry already reversed")
            postings = entry["postings"]
            transfers = []
            for i in range(0, len(postings), 2):
                source, _ = postings[i]
                target, amount = postings[i + 1]
                transfers.append((source, target, amount))
            rev_transfers = [(target, source, amount) for source, target, amount in reversed(transfers)]
            simulated = dict(self._store.balances)
            rev_postings = []
            for source, target, amount in rev_transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("source and target must be different")
                if source not in simulated:
                    raise KeyError(source)
                if target not in simulated:
                    raise KeyError(target)
                if simulated[source] < amount:
                    raise ValueError("Insufficient funds")
                simulated[source] -= amount
                simulated[target] += amount
                rev_postings.append((source, -amount))
                rev_postings.append((target, amount))
            self._store.balances.update(simulated)
            rev_id = self._store.append(rev_postings)
            self._store.reversed.add(entry_id)
            self._store.reversal_entries.add(rev_id)
            self._store.requests[key] = (rev_id, "reverse", entry_id)
            return rev_id

    def balance(self, account):
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
