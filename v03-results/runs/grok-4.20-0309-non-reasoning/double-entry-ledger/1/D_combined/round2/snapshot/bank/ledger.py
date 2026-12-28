from .models import validate_amount, copy_entry
import threading
from collections import defaultdict
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()
        self._account_locks = defaultdict(threading.RLock)

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        if account is None:
            raise ValueError("Duplicate account")
        with self._account_locks[account]:
            with self._lock:
                if account in self._store.balances:
                    raise ValueError("Duplicate account")
                self._store.balances[account] = initial
                self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical source and target")
        op = ("transfer", (source, target, amount))
        locks = sorted([self._account_locks[a] for a in (source, target)], key=id)
        for lock in locks:
            lock.acquire()
        try:
            with self._lock:
                if key in self._store.requests:
                    prev_op, entry_id = self._store.requests[key]
                    if prev_op == op:
                        return entry_id
                    raise ValueError("Idempotency key reused")
                if source not in self._store.balances:
                    raise KeyError(source)
                if target not in self._store.balances:
                    raise KeyError(target)
                if self._store.balances[source] < amount:
                    raise ValueError("Insufficient funds")
                self._store.balances[source] -= amount
                self._store.balances[target] += amount
                entry_id = self._store.append([(source, -amount), (target, amount)])
                self._store.requests[key] = (op, entry_id)
                return entry_id
        finally:
            for lock in reversed(locks):
                lock.release()

    def batch(self, transfers, key):
        if not transfers:
            raise ValueError("Empty batch")
        op = ("batch", tuple(tuple(t) for t in transfers))
        accounts = set()
        for t in transfers:
            if len(t) != 3:
                raise ValueError("Invalid transfer")
            s, tgt, _ = t
            accounts.update([s, tgt])
        locks = sorted([self._account_locks[a] for a in accounts], key=id)
        for lock in locks:
            lock.acquire()
        try:
            with self._lock:
                if key in self._store.requests:
                    prev_op, entry_id = self._store.requests[key]
                    if prev_op == op:
                        return entry_id
                    raise ValueError("Idempotency key reused")
                balances = dict(self._store.balances)
                postings = []
                for transfer in transfers:
                    source, target, amount = transfer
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
                    postings.append((source, -amount))
                    postings.append((target, amount))
                self._store.balances.update(balances)
                entry_id = self._store.append(postings)
                self._store.requests[key] = (op, entry_id)
                return entry_id
        finally:
            for lock in reversed(locks):
                lock.release()

    def balance(self, account):
        with self._lock:
            if account not in self._store.balances or account is None:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return {k: v for k, v in self._store.balances.items() if k is not None}

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def reverse(self, entry_id, key):
        if not isinstance(entry_id, int) or entry_id < 1:
            raise ValueError("Unknown entry id")
        op = ("reverse", entry_id)
        with self._lock:
            if key in self._store.requests:
                prev_op, prev_id = self._store.requests[key]
                if prev_op == op:
                    return prev_id
                raise ValueError("Idempotency key reused")
            if entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")
            entry = self._store.entries[entry_id - 1]
            if entry["id"] != entry_id:
                raise ValueError("Unknown entry id")
            if len(entry["postings"]) == 2 and any(a is None for a, _ in entry["postings"]):
                raise ValueError("Opening entries")
            if any(d < 0 for _, d in entry["postings"] if d != 0):
                raise ValueError("Reversal entries")
            if entry_id in self._store.reversed:
                raise ValueError("An entry can be reversed only once")
            # Compute reversal: reverse order, negate deltas
            rev_postings = [(acc, -delta) for acc, delta in reversed(entry["postings"])]
            accounts = {acc for acc, _ in rev_postings if acc is not None}
            if not accounts:
                raise ValueError("Invalid reversal")
            locks = sorted((self._account_locks[a] for a in accounts), key=id)
        for lock in locks:
            lock.acquire()
        try:
            with self._lock:
                # Re-check under full lock (idempotency may have changed)
                if key in self._store.requests:
                    prev_op, prev_id = self._store.requests[key]
                    if prev_op == op:
                        return prev_id
                    raise ValueError("Idempotency key reused")
                if entry_id in self._store.reversed:
                    raise ValueError("An entry can be reversed only once")
                balances = dict(self._store.balances)
                for acc, delta in rev_postings:
                    if acc is None:
                        continue
                    if acc not in balances:
                        raise KeyError(acc)  # Should not happen
                    if delta > 0 and balances[acc] < delta:  # debit check
                        raise ValueError("Insufficient funds")
                    balances[acc] += delta  # apply temp
                # Apply
                self._store.balances.update(balances)
                rev_id = self._store.append(rev_postings)
                self._store.reversed.add(entry_id)
                self._store.requests[key] = (op, rev_id)
                return rev_id
        finally:
            for lock in reversed(locks):
                lock.release()
