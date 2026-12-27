import threading

from .models import copy_entry, validate_amount
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        # All public operations must be thread-safe.
        self._lock = threading.RLock()

    def _validate_account_exists(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _validate_open_account(self, account):
        if account in self._store.balances:
            raise ValueError("Account already exists")

    def _apply_entry_atomically(self, postings, entry_id):
        # Apply a journal entry's postings to balances.
        for account, delta in postings:
            if account is None:
                continue
            self._store.balances[account] = self._store.balances.get(account, 0) + delta

    def _validate_transfer_payload(self, source, target, amount):
        if source == target:
            raise ValueError("Source and target must be different")
        validate_amount(amount)
        self._validate_account_exists(source)
        self._validate_account_exists(target)

        if self._store.balances[source] < amount:
            raise ValueError("Insufficient funds")

    def _idempotency_check(self, op_name, payload, key):
        # Returns existing entry id if already processed, else None.
        if key not in self._store.requests:
            return None
        rec = self._store.requests[key]
        if rec["op"] != op_name or rec["payload"] != payload:
            raise ValueError("Idempotency key reused with different payload")
        return rec["entry_id"]

    def _reserve_idempotency_on_success(self, key, op_name, payload, entry_id):
        self._store.requests[key] = {"op": op_name, "payload": payload, "entry_id": entry_id}

    def open(self, account, initial=0):
        with self._lock:
            # Opening creates a new account with a nonnegative integer balance.
            if account in self._store.balances:
                raise ValueError("Account already exists")
            validate_amount(initial, allow_zero=True)

            # Record opening as a single balanced journal entry against external account None.
            entry_id = self._store.append([(account, initial), (None, -initial)])
            # Apply balances.
            self._store.balances[account] = initial
            return entry_id

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = (source, target, amount)
            existing = self._idempotency_check("transfer", payload, key)
            if existing is not None:
                return existing

            # Validate + simulate to ensure failure changes nothing.
            self._validate_transfer_payload(source, target, amount)

            postings = [(source, -amount), (target, amount)]
            entry_id = self._store.append(postings)

            # Apply after journal entry creation to preserve root-cause for failures.
            self._apply_entry_atomically(postings, entry_id)

            self._reserve_idempotency_on_success(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")

            # Normalize payload for idempotency.
            payload = tuple(transfers)
            existing = self._idempotency_check("batch", payload, key)
            if existing is not None:
                return existing

            # Validate and apply atomically: either all transfers apply or none.
            # We'll simulate balances locally first.
            simulated = dict(self._store.balances)
            for source, target, amount in transfers:
                if source == target:
                    raise ValueError("Source and target must be different")
                validate_amount(amount)
                if source not in simulated:
                    raise KeyError(source)
                if target not in simulated:
                    raise KeyError(target)
                if simulated[source] < amount:
                    raise ValueError("Insufficient funds")

                simulated[source] -= amount
                simulated[target] += amount

            postings = []
            for source, target, amount in transfers:
                postings.append((source, -amount))
                postings.append((target, amount))

            # Single journal entry for the whole batch.
            entry_id = self._store.append(postings)

            # Apply the resulting simulated balances.
            for account, new_balance in simulated.items():
                self._store.balances[account] = new_balance

            self._reserve_idempotency_on_success(key, "batch", payload, entry_id)
            return entry_id

    def balance(self, account):
        with self._lock:
            self._validate_account_exists(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
