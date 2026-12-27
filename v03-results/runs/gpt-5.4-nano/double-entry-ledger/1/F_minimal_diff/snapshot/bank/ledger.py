from __future__ import annotations

import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.RLock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Account already exists")
            # Opening is recorded as a single balanced journal entry.
            entry_id = self._store.append([(account, initial), (None, -initial)])
            self._store.balances[account] = initial
            # Store the initial state with the entry id only for completeness.
            # (Not exposed publicly; idempotency keys don't apply to open.)
            return entry_id

    def _validate_transfer_args(self, source, target, amount):
        validate_amount(amount)
        if source == target:
            raise ValueError("Source and target must differ")

    def _apply_postings(self, postings):
        for acct, delta in postings:
            if acct is None:
                continue
            # Unknown accounts should raise KeyError.
            if acct not in self._store.balances:
                raise KeyError(acct)
            self._store.balances[acct] += delta

    def transfer(self, source, target, amount, key):
        self._validate_transfer_args(source, target, amount)

        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                op, payload, entry_id = existing
                if op != "transfer" or payload != (source, target, amount):
                    raise ValueError("Idempotency key reuse with different payload")
                return entry_id

            # Perform atomically: compute and apply under the same lock,
            # and only reserve the key after successful completion.
            if source not in self._store.balances or target not in self._store.balances:
                # If either is unknown, treat as KeyError.
                if source not in self._store.balances:
                    raise KeyError(source)
                raise KeyError(target)

            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            postings = [(source, -amount), (target, amount)]
            # Apply postings.
            for acct, delta in postings:
                self._store.balances[acct] += delta

            entry_id = self._store.append(postings)
            # Reserve key only after success.
            self._store.requests[key] = (
                "transfer",
                (source, target, amount),
                entry_id,
            )
            return entry_id

    def batch(self, transfers, key):
        if not transfers:
            raise ValueError("Empty batch")

        # Validate all transfer args up front (amounts/identity).
        validated = []
        for source, target, amount in transfers:
            self._validate_transfer_args(source, target, amount)
            validated.append((source, target, amount))

        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                op, payload, entry_id = existing
                if op != "batch" or payload != tuple(validated):
                    raise ValueError("Idempotency key reuse with different payload")
                return entry_id

            # Unknown accounts / insufficient funds must not partially apply.
            # Compute deltas against a copy, then commit.
            balances = dict(self._store.balances)
            for source, target, amount in validated:
                if source not in balances:
                    raise KeyError(source)
                if target not in balances:
                    raise KeyError(target)
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                balances[source] -= amount
                balances[target] += amount

            # Commit.
            self._store.balances = balances
            # Build journal postings for a single entry.
            # Note: postings are net deltas across the batch (still balanced).
            net = {}
            for source, target, amount in validated:
                net[source] = net.get(source, 0) - amount
                net[target] = net.get(target, 0) + amount
            postings = [(acct, delta) for acct, delta in net.items() if delta != 0]

            entry_id = self._store.append(postings)
            self._store.requests[key] = (
                "batch",
                tuple(validated),
                entry_id,
            )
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
