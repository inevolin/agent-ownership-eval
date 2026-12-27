"""Double-entry ledger implementation.

This module provides a thread-safe in-memory ledger supporting:
- Opening accounts with a journal entry against the special external account None.
- Transfers and atomic batches with idempotency.
- Reversing existing entries with idempotency.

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
        """Build a stable payload fingerprint for idempotency validation."""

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
        """Apply postings to balances (posting to None is ignored)."""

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

    def _idempotency_check_or_record(
        self, key: object, operation: str, payload: object
    ) -> Optional[int]:
        """If key exists: validate payload/operation match and return entry id."""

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
        """Atomically move amount from source to target."""

        with self._lock:
            self._validate_transfer_amount_and_params(source, target, amount)

            payload = (source, target, amount)
            existing_id = None
            if key in self._store.requests:
                existing_id = self._idempotency_check_or_record(key, "transfer", payload)
                if existing_id is not None:
                    return existing_id

            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            postings = [(source, -amount), (target, amount)]
            self._apply_postings(postings)
            entry_id = self._store.append(postings)
            self._record_idempotency(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers: List[Tuple[object, object, int]], key: object) -> int:
        """Apply a list of transfers atomically as a single journal entry."""

        if not isinstance(transfers, list):
            transfers = list(transfers)

        if len(transfers) == 0:
            raise ValueError("Empty batch")

        with self._lock:
            normalized_transfers: List[Tuple[object, object, int]] = []
            for t in transfers:
                if not (isinstance(t, tuple) and len(t) == 3):
                    raise ValueError("Invalid transfer payload")
                s, tar, amt = t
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

            working: Dict[object, int] = dict(self._store.balances)
            combined_postings: List[Posting] = []

            for s, tar, amt in normalized_transfers:
                if working[s] < amt:
                    raise ValueError("Insufficient funds")
                working[s] -= amt
                working[tar] += amt
                combined_postings.append((s, -amt))
                combined_postings.append((tar, amt))

            # Apply to balances.
            self._apply_postings(combined_postings)
            entry_id = self._store.append(combined_postings)
            self._record_idempotency(key, "batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id: int, key: object) -> int:
        """Create a new journal entry reversing an existing transfer/batch entry."""

        with self._lock:
            validate_amount(entry_id, allow_zero=False)  # also rejects bool
            if entry_id <= 0:
                raise ValueError("Invalid entry id")

            if entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")

            if not hasattr(self._store, "reversals"):
                # backward compatibility if Storage changed
                self._store.reversals = {}

            # Idempotency: successful reversal repeats return original reversal id.
            if key in self._store.requests:
                payload = (entry_id,)
                existing_id = self._idempotency_check_or_record(key, "reverse", payload)
                if existing_id is not None:
                    return existing_id

            original = self._store.entries[entry_id - 1]
            original_postings: List[Posting] = original["postings"]

            # Validate that this is a transfer/batch entry (not an opening entry).
            # Opening entries include a posting against external account None.
            if any(acct is None for acct, _ in original_postings):
                raise ValueError("Cannot reverse opening entry")

            # Ensure it hasn't already been reversed.
            if entry_id in self._store.reversals:
                # If a different reversal key attempted, it should be treated as a conflict.
                raise ValueError("Entry already reversed")

            # Build reverse postings: reverse direction of each underlying transfer.
            # Original entries are produced by transfer/batch so postings are in pairs:
            # (from, -amt), (to, +amt) for each transfer.
            # For reversal we need (from, +amt), (to, -amt) in reverse order.
            if len(original_postings) % 2 != 0 or len(original_postings) == 0:
                raise ValueError("Invalid entry")

            transfers: List[Tuple[object, object, int]] = []
            for i in range(0, len(original_postings), 2):
                a1, d1 = original_postings[i]
                a2, d2 = original_postings[i + 1]
                if a1 is None or a2 is None:
                    raise ValueError("Cannot reverse opening entry")
                # Must be exactly (acct, -amt) then (acct, +amt)
                if not (d1 < 0 and d2 > 0 and -d1 == d2 and a1 != a2):
                    raise ValueError("Invalid entry")
                amt = -d1
                transfers.append((a1, a2, amt))

            reverse_postings: List[Posting] = []
            # Check sufficient funds atomically using working balances.
            working: Dict[object, int] = dict(self._store.balances)
            for s, tar, amt in reversed(transfers):
                # Reverse transfer: tar -> s for same amt
                if working[tar] < amt:
                    raise ValueError("Insufficient funds")
                working[tar] -= amt
                working[s] += amt
                reverse_postings.append((tar, -amt))
                reverse_postings.append((s, amt))

            # Apply and append.
            self._apply_postings(reverse_postings)
            reversal_id = self._store.append(reverse_postings)

            # Record reversal usage (only after success).
            self._store.reversals[entry_id] = reversal_id
            self._record_idempotency(key, "reverse", (entry_id,), reversal_id)
            return reversal_id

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
