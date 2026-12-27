"""Double-entry ledger implementation.

This module provides a thread-safe in-memory ledger supporting:
- Opening accounts with a journal entry against the special external account None.
- Transfers and atomic batches with idempotency.

All mutation is protected by a single re-entrant lock to ensure that public
methods observe a consistent state and that concurrent operations remain
atomic.
"""

from __future__ import annotations

import threading
from typing import Dict, Iterable, List, Optional, Tuple

from .models import copy_entry, validate_amount
from .storage import Storage


Posting = Tuple[object, int]


class Ledger:
    def __init__(self):
        self._store = Storage()
        # Single lock ensures atomicity across balances + journal + idempotency.
        self._lock = threading.RLock()

    def _validate_account_exists(self, account: object) -> None:
        # The external account is special and not directly accessible.
        if account is None:
            raise KeyError("External account is not accessible")
        if account not in self._store.balances:
            raise KeyError(account)

    @staticmethod
    def _operation_fingerprint(operation: str, payload: object) -> object:
        """Build a stable payload fingerprint for idempotency validation.

        payload is already validated/normalized by the caller.
        """

        return (operation, payload)

    def open(self, account: object, initial: int = 0) -> None:
        """Create a new account with a nonnegative integer opening balance."""

        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")

            # Opening is recorded as a single balanced journal entry.
            # Posting sum must be zero: +initial (account) and -initial (external).
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def _apply_postings(self, postings: Iterable[Posting]) -> None:
        """Apply a list of (account, delta) postings.

        Assumes accounts have been validated and postings are balanced.
        """

        for acct, delta in postings:
            if acct is None:
                continue
            self._store.balances[acct] += delta

    def _validate_transfer_amount_and_params(
        self, source: object, target: object, amount: int
    ) -> None:
        validate_amount(amount)
        if source == target:
            raise ValueError("Source and target must differ")
        self._validate_account_exists(source)
        self._validate_account_exists(target)

    def _reserve_idempotency(self, key: object) -> None:
        # Reserve is only used once we are sure the operation is valid.
        # For failed operations we must not record the key.
        if key in self._store.requests:
            return

    def _idempotency_check_or_record(
        self, key: object, operation: str, payload: object
    ) -> Optional[int]:
        """If key exists: validate payload/operation match and return entry id.

        If key not exists: return None and caller must record it after committing.
        """

        fingerprint = self._operation_fingerprint(operation, payload)
        record = self._store.requests.get(key)
        if record is None:
            return None
        if record != fingerprint:
            raise ValueError("Idempotency key used for different operation")
        return self._store.requests_entry_id[key]

    def _record_idempotency(self, key: object, operation: str, payload: object, entry_id: int) -> None:
        fingerprint = self._operation_fingerprint(operation, payload)
        self._store.requests[key] = fingerprint
        self._store.requests_entry_id[key] = entry_id

    def transfer(self, source: object, target: object, amount: int, key: object) -> int:
        """Atomically move amount from source to target.

        Returns the id of the created journal entry (or the original id if the
        idempotency key is repeated with the same operation and payload).
        """

        with self._lock:
            # Validate and compute required postings first.
            self._validate_transfer_amount_and_params(source, target, amount)

            # Normalize payload for idempotency.
            payload = (source, target, amount)
            existing_id = None
            if key in self._store.requests:
                # Validate operation/payload match.
                existing_id = self._idempotency_check_or_record(key, "transfer", payload)
                if existing_id is not None:
                    return existing_id

            # Insufficient funds validation must happen before any state change.
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            postings = [(source, -amount), (target, amount)]

            # Apply then append journal entry.
            self._apply_postings(postings)
            entry_id = self._store.append(postings)

            # Record idempotency only after success.
            self._record_idempotency(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers: List[Tuple[object, object, int]], key: object) -> int:
        """Apply a list of transfers atomically as a single journal entry."""

        if not isinstance(transfers, list):
            # Keep behavior strict; tests pass lists.
            transfers = list(transfers)

        if len(transfers) == 0:
            raise ValueError("Empty batch")

        with self._lock:
            # Validate all transfers and pre-check idempotency.
            normalized_transfers: List[Tuple[object, object, int]] = []
            for t in transfers:
                if not (isinstance(t, tuple) and len(t) == 3):
                    raise ValueError("Invalid transfer payload")
                s, tar, amt = t
                # Validate amount and identical accounts now.
                validate_amount(amt)
                if s == tar:
                    raise ValueError("Source and target must differ")
                self._validate_account_exists(s)
                self._validate_account_exists(tar)
                normalized_transfers.append((s, tar, amt))

            payload = tuple(normalized_transfers)
            if key in self._store.requests:
                existing_id = self._idempotency_check_or_record(key, "batch", payload)
                if existing_id is not None:
                    return existing_id

            # Simulation using a local working copy of balances.
            # Must preserve original state on failure.
            working: Dict[object, int] = {acct: bal for acct, bal in self._store.balances.items()}

            combined_postings: List[Posting] = []
            for s, tar, amt in normalized_transfers:
                if working[s] < amt:
                    raise ValueError("Insufficient funds")
                working[s] -= amt
                working[tar] += amt
                combined_postings.append((s, -amt))
                combined_postings.append((tar, amt))

            # Commit: apply deltas relative to current balances.
            # Compute postings for journal and apply them.
            # Ensure postings sum to zero (double-entry property).
            if sum(delta for _, delta in combined_postings) != 0:
                # Should be impossible if transfer logic is correct.
                raise AssertionError("Postings not balanced")

            # Apply to store balances.
            for acct, delta in combined_postings:
                # external account None never appears in transfers.
                self._store.balances[acct] += delta

            entry_id = self._store.append(combined_postings)
            self._record_idempotency(key, "batch", payload, entry_id)
            return entry_id

    def balance(self, account: object) -> int:
        """Return a copy of the account balance."""

        with self._lock:
            self._validate_account_exists(account)
            return int(self._store.balances[account])

    def snapshot(self) -> Dict[object, int]:
        """Return a consistent copy of all account balances."""

        with self._lock:
            return dict(self._store.balances)

    def journal(self) -> List[dict]:
        """Return a consistent copy of the journal entries."""

        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
