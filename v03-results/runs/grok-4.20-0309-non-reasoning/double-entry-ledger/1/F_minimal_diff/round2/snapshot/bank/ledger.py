from threading import RLock
from .models import validate_amount, copy_entry
from .storage import Storage

class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account is None or account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        with self._lock:
            if key in self._store.requests:
                op, payload, eid = self._store.requests[key]
                if op == "transfer" and payload == (source, target, amount):
                    return eid
                raise ValueError("Idempotency key reuse")
            validate_amount(amount)
            if source == target:
                raise ValueError("Identical source and target")
            if source not in self._store.balances or target not in self._store.balances:
                raise KeyError(source if source not in self._store.balances else target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            eid = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = ("transfer", (source, target, amount), eid)
            return eid

    def batch(self, transfers, key):
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")
            if key in self._store.requests:
                op, payload, eid = self._store.requests[key]
                if op == "batch" and payload == transfers:
                    return eid
                raise ValueError("Idempotency key reuse")
            temp_balances = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Identical source and target")
                if source not in temp_balances or target not in temp_balances:
                    raise KeyError(source if source not in temp_balances else target)
                if temp_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                temp_balances[source] -= amount
                temp_balances[target] += amount
                postings.extend([(source, -amount), (target, amount)])
            for account in temp_balances:
                self._store.balances[account] = temp_balances[account]
            eid = self._store.append(postings)
            self._store.requests[key] = ("batch", list(transfers), eid)
            return eid

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def reverse(self, entry_id, key):
        with self._lock:
            if key in self._store.requests:
                op, payload, eid = self._store.requests[key]
                if op == "reverse" and payload == entry_id:
                    return eid
                raise ValueError("Idempotency key reuse")
            if not isinstance(entry_id, int) or entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")
            entry = self._store.entries[entry_id - 1]
            if any(account is None for account, _ in entry["postings"]):
                raise ValueError("Opening entries")
            if entry_id in self._store.reversal_ids:
                raise ValueError("Reversal entries")
            if entry_id in self._store.reversed:
                raise ValueError("Entry already reversed")
            postings = entry["postings"]
            if len(postings) % 2 != 0 or len(postings) == 0:
                raise ValueError("Invalid entry")
            transfers = []
            for i in range(0, len(postings), 2):
                (source, dsource), (target, dtarget) = postings[i:i+2]
                if dsource >= 0 or dtarget <= 0 or -dsource != dtarget:
                    raise ValueError("Invalid entry")
                amount = -dsource
                validate_amount(amount)
                transfers.append((source, target, amount))
            rev_transfers = [(target, source, amount) for source, target, amount in reversed(transfers)]
            temp_balances = dict(self._store.balances)
            rpostings = []
            for source, target, amount in rev_transfers:
                if source not in temp_balances or target not in temp_balances:
                    raise KeyError(source if source not in temp_balances else target)
                if temp_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                temp_balances[source] -= amount
                temp_balances[target] += amount
                rpostings.extend([(source, -amount), (target, amount)])
            for account in temp_balances:
                self._store.balances[account] = temp_balances[account]
            eid = self._store.append(rpostings)
            self._store.reversed.add(entry_id)
            self._store.reversal_ids.add(eid)
            self._store.requests[key] = ("reverse", entry_id, eid)
            return eid
