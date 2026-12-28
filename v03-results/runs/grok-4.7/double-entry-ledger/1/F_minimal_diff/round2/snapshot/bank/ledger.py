import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account is None or account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            entry_id = self._store.append([(account, initial), (None, -initial)])
            self._store.kinds[entry_id] = "open"
            return entry_id

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = (source, target, amount)
            return self._apply("transfer", payload, key, (payload,))

    def batch(self, transfers, key):
        with self._lock:
            payload = tuple((source, target, amount) for source, target, amount in transfers)
            if not payload:
                self._require_new_or_same("batch", payload, key)
                raise ValueError("Empty batch")
            return self._apply("batch", payload, key, payload)

    def reverse(self, entry_id, key):
        with self._lock:
            payload = entry_id
            replay = self._require_new_or_same("reverse", payload, key)
            if replay is not None:
                return replay
            transfers = self._reversal_transfers(entry_id)
            running, postings = self._plan(transfers)
            for account, balance in running.items():
                self._store.balances[account] = balance
            reversal_id = self._store.append(postings)
            self._store.kinds[reversal_id] = "reverse"
            self._store.reversed.add(entry_id)
            self._store.requests[key] = ("reverse", payload, reversal_id)
            return reversal_id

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

    def _require_new_or_same(self, op, payload, key):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        stored_op, stored_payload, entry_id = existing
        if stored_op != op or stored_payload != payload:
            raise ValueError("Idempotency key reused")
        return entry_id

    def _reversal_transfers(self, entry_id):
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ValueError("Unknown entry")
        if entry_id < 1 or entry_id > len(self._store.entries):
            raise ValueError("Unknown entry")
        kind = self._store.kinds.get(entry_id)
        if kind in ("open", "reverse") or kind is None:
            raise ValueError("Entry is not reversible")
        if entry_id in self._store.reversed:
            raise ValueError("Entry already reversed")
        postings = self._store.entries[entry_id - 1]["postings"]
        transfers = []
        for index in range(0, len(postings), 2):
            source, source_delta = postings[index]
            target, _target_delta = postings[index + 1]
            transfers.append((target, source, -source_delta))
        transfers.reverse()
        return transfers

    def _plan(self, transfers):
        running = {}
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source == target:
                raise ValueError("Identical accounts")
            if source not in self._store.balances:
                raise KeyError(source)
            if target not in self._store.balances:
                raise KeyError(target)
            source_balance = running.get(source, self._store.balances[source])
            if source_balance < amount:
                raise ValueError("Insufficient funds")
            running[source] = source_balance - amount
            running[target] = running.get(target, self._store.balances[target]) + amount
            postings.append((source, -amount))
            postings.append((target, amount))
        return running, postings

    def _apply(self, op, payload, key, transfers):
        replay = self._require_new_or_same(op, payload, key)
        if replay is not None:
            return replay

        running, postings = self._plan(transfers)
        for account, balance in running.items():
            self._store.balances[account] = balance
        entry_id = self._store.append(postings)
        self._store.kinds[entry_id] = op
        self._store.requests[key] = (op, payload, entry_id)
        return entry_id
