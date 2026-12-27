from __future__ import annotations

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()

    def open(self, account, initial=0):
        # Nonnegative integer, booleans excluded
        validate_amount(initial, allow_zero=True)
        with self._store.lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")

            # Record opening as a single balanced journal entry.
            postings = [(account, initial), (None, -initial)]
            # Ensure the entry id assignment is consistent: append allocates next id.
            entry_id = self._store.append(postings)
            self._store.balances[account] = initial
            return entry_id

    def _check_accounts_for_transfer(self, source, target):
        # Caller holds lock
        if source not in self._store.balances or target not in self._store.balances:
            raise KeyError("Unknown account")
        if source == target:
            raise ValueError("Source and target must differ")

    def _idempotency_check(self, key, op, payload_repr):
        # Caller holds lock
        if key in self._store.requests:
            existing_op, existing_payload, existing_id = self._store.requests[key]
            if existing_op != op or existing_payload != payload_repr:
                raise ValueError("Idempotency key reused with different operation")
            return existing_id
        return None

    def _idempotency_reserve(self, key, op, payload_repr, entry_id):
        # Caller holds lock. Reservation happens only after successful append.
        self._store.requests[key] = (op, payload_repr, entry_id)

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        payload_repr = (source, target, amount)
        op = "transfer"

        with self._store.lock:
            self._check_accounts_for_transfer(source, target)
            existing_id = self._idempotency_check(key, op, payload_repr)
            if existing_id is not None:
                return existing_id

            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            # Apply atomically: if we append succeeds, commit balances and reserve key.
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._idempotency_reserve(key, op, payload_repr, entry_id)
            return entry_id

    def batch(self, transfers, key):
        if not transfers:
            raise ValueError("Empty batch")

        # Validate transfer payload eagerly (amounts, structure) to preserve atomicity.
        op = "batch"
        normalized = []
        for t in transfers:
            if not (isinstance(t, tuple) or isinstance(t, list)) or len(t) != 3:
                raise ValueError("Invalid transfer")
            source, target, amount = t
            validate_amount(amount)
            if source == target:
                raise ValueError("Source and target must differ")
            normalized.append((source, target, amount))

        payload_repr = tuple(normalized)

        with self._store.lock:
            existing_id = self._idempotency_check(key, op, payload_repr)
            if existing_id is not None:
                return existing_id

            # Check accounts exist before mutating.
            for source, target, _amount in normalized:
                self._check_accounts_for_transfer(source, target)

            # Compute resulting balances without committing, to allow rollback on failure.
            new_balances = dict(self._store.balances)
            for source, target, amount in normalized:
                if new_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                new_balances[source] -= amount
                new_balances[target] += amount

            # Commit balances and journal entry.
            # Each transfer contributes two postings, summed across the batch.
            postings = []
            for source, target, amount in normalized:
                postings.append((source, -amount))
                postings.append((target, amount))

            # Commit
            self._store.balances = new_balances
            entry_id = self._store.append(postings)
            self._idempotency_reserve(key, op, payload_repr, entry_id)
            return entry_id

    def balance(self, account):
        with self._store.lock:
            # External account None is intentionally not accessible via balance().
            if account is None:
                raise KeyError("Unknown account")
            return self._store.balances[account]

    def snapshot(self):
        with self._store.lock:
            return dict(self._store.balances)

    def journal(self):
        with self._store.lock:
            return [copy_entry(entry) for entry in self._store.entries]
