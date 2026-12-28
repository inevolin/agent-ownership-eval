from .models import validate_amount, copy_entry
from .storage import Storage
import threading


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        """Create account with nonnegative initial balance, recording vs external None."""
        validate_amount(initial, allow_zero=True)
        with self._lock:
            # None is special external account; prevent duplicate or None accounts
            if account is None or account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            # opening balance recorded as balanced journal entry
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        """Atomic transfer with idempotency key; returns journal entry id."""
        validate_amount(amount)
        if source == target:
            raise ValueError("identical source and target")
        with self._lock:
            # check idempotency first: same op+payload reuses, else error
            # failed ops do not record key (see below)
            if key in self._store.requests:
                op, payload, entry_id = self._store.requests[key]
                if (op == "transfer" and
                        payload == (source, target, amount)):
                    return entry_id
                else:
                    raise ValueError("Idempotency key reuse")
            # unknown accounts -> KeyError; assumes accounts hashable
            for acc in (source, target):
                if acc not in self._store.balances:
                    raise KeyError(acc)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append(
                [(source, -amount), (target, amount)])
            # record idempotency only on success
            self._store.requests[key] = (
                "transfer", (source, target, amount), entry_id)
            return entry_id

    def batch(self, transfers, key):
        """Apply multiple transfers atomically as one journal entry with idempotency.
        Checks and applies in sequence so later transfers can use earlier funds.
        """
        if not transfers:
            raise ValueError("empty batch")
        # validate amounts and self-transfers outside lock for fail-fast
        # (still guards all edge cases before any mutation)
        for tr in transfers:
            source, target, amount = tr
            validate_amount(amount)
            if source == target:
                raise ValueError("identical source and target")
        with self._lock:
            # normalize payload for comparison (tuple of tuples, handles list-of-lists)
            payload = tuple((s, t, a) for s, t, a in transfers)
            if key in self._store.requests:
                op, stored, eid = self._store.requests[key]
                if op == "batch" and stored == payload:
                    return eid
                else:
                    raise ValueError("Idempotency key reuse")
            # simulate to check in order + rollback on any failure (no partial state)
            temp = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                for acc in (source, target):
                    if acc not in temp:
                        raise KeyError(acc)
                if temp[source] < amount:
                    raise ValueError("Insufficient funds")
                temp[source] -= amount
                temp[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            self._store.balances.update(temp)
            entry_id = self._store.append(postings)
            self._store.requests[key] = ("batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        """Reverse prior transfer or batch as new atomic journal entry.
        Reorders and inverts original transfers; fails atomically on insufficient funds.
        Only once per entry; openings and reversals raise ValueError.
        Idempotent like transfer/batch.
        """
        with self._lock:
            if key in self._store.requests:
                op, payload, eid = self._store.requests[key]
                if op == "reverse" and payload == entry_id:
                    return eid
                else:
                    raise ValueError("Idempotency key reuse")
            if (not isinstance(entry_id, int) or
                    entry_id < 1 or entry_id > len(self._store.entries)):
                raise ValueError("Unknown entry id")
            entry = self._store.entries[entry_id - 1]
            postings = entry["postings"]
            if any(account is None for account, _ in postings):
                raise ValueError("Opening entries")
            if entry_id in self._store.reversals:
                raise ValueError("An entry can be reversed only once")
            if entry_id in self._store.reversals.values():
                raise ValueError("Reversal entries")
            # reverse order of transfers and their directions via negated reversed postings
            rev_postings = [(account, -delta)
                            for account, delta in reversed(postings)]
            # simulate in transfer order (pairs) for funds checks like batch
            temp = dict(self._store.balances)
            for i in range(0, len(rev_postings), 2):
                source, sdelta = rev_postings[i]
                target, tdelta = rev_postings[i + 1]
                amount = -sdelta
                for acc in (source, target):
                    if acc not in temp:
                        raise KeyError(acc)
                if temp[source] < amount:
                    raise ValueError("Insufficient funds")
                temp[source] -= amount
                temp[target] += amount
            self._store.balances.update(temp)
            rev_id = self._store.append(rev_postings)
            self._store.reversals[entry_id] = rev_id
            self._store.requests[key] = ("reverse", entry_id, rev_id)
            return rev_id

    def balance(self, account):
        """Return balance; external/unknown accounts raise KeyError.
        Thread-safe consistent read.
        """
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        """Consistent copy of all account balances (no external)."""
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        """Consistent copy of all journal entries."""
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
