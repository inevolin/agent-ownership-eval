from __future__ import annotations

import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.RLock()

    def _require_existing_account(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _validate_transfer_args(self, source, target, amount):
        if source == target:
            raise ValueError("Source and target must be different")
        validate_amount(amount)  # positive integer, excluding bool

    def _reserve_or_reject_idempotency(self, key, op_name, payload):
        """Return existing entry id if already applied; otherwise reserve key.

        Must be called under _lock.
        """
        if key in self._store.requests:
            recorded_op, recorded_payload, entry_id = self._store.requests[key]
            if recorded_op != op_name or recorded_payload != payload:
                raise ValueError("Idempotency key reused with different operation")
            return entry_id

        # Reserve key with a placeholder that gets finalized on success.
        self._store.requests[key] = (op_name, payload, None)
        return None

    def _finalize_idempotency(self, key, entry_id):
        op_name, payload, _ = self._store.requests[key]
        self._store.requests[key] = (op_name, payload, entry_id)

    def _fail_idempotency(self, key):
        # Failed operations do not reserve their key.
        if key in self._store.requests:
            del self._store.requests[key]

    def open(self, account, initial=0):
        # Not idempotent; duplicates raise ValueError.
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Account already exists")

            # Opening balances are recorded as a single balanced journal entry
            # against the special external account None.
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._lock:
            self._reserve_or_reject_idempotency(key, "transfer", payload)
            # Re-fetch result for the fast-path (existing entry)
            existing = self._store.requests[key][2]
            if existing is not None:
                return existing

            try:
                before_balances = dict(self._store.balances)
                before_entries_len = len(self._store.entries)

                self._require_existing_account(source)
                self._require_existing_account(target)
                self._validate_transfer_args(source, target, amount)
                if self._store.balances[source] < amount:
                    raise ValueError("Insufficient funds")

                # Apply atomically
                self._store.balances[source] -= amount
                self._store.balances[target] += amount
                entry_id = self._store.append([(source, -amount), (target, amount)])

                self._finalize_idempotency(key, entry_id)
                return entry_id
            except Exception:
                self._store.balances = before_balances
                del self._store.entries[before_entries_len:]
                self._fail_idempotency(key)
                raise

    def batch(self, transfers, key):
        # transfers: list of (source, target, amount)
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")

            payload = tuple(tuple(t) for t in transfers)
            self._reserve_or_reject_idempotency(key, "batch", payload)
            existing = self._store.requests[key][2]
            if existing is not None:
                return existing

            try:
                # Take a consistent snapshot for rollback.
                before_balances = dict(self._store.balances)
                before_entries_len = len(self._store.entries)
                before_requests = dict(self._store.requests)
                # Apply sequentially, using the ledger's current balances as it changes.
                for source, target, amount in transfers:
                    self._require_existing_account(source)
                    self._require_existing_account(target)
                    self._validate_transfer_args(source, target, amount)
                    if self._store.balances[source] < amount:
                        raise ValueError("Insufficient funds")
                    self._store.balances[source] -= amount
                    self._store.balances[target] += amount

                # One balanced journal entry for the entire batch.
                postings = []
                # postings must sum to zero. Compute from net deltas.
                net = {}
                for source, target, amount in transfers:
                    net[source] = net.get(source, 0) - amount
                    net[target] = net.get(target, 0) + amount
                postings = list(net.items())
                entry_id = self._store.append(postings)

                self._finalize_idempotency(key, entry_id)
                return entry_id
            except Exception:
                # Restore exact pre-state on any failure (including after postings).
                self._store.balances = before_balances
                del self._store.entries[before_entries_len:]
                self._store.requests = before_requests
                raise

    def balance(self, account):
        with self._lock:
            self._require_existing_account(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
