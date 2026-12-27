from __future__ import annotations

import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.RLock()

    def _require_existing_account(self, account):
        # External account (None) is not accessible via balance().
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

    # transfer() implemented later with metadata support for reverse()

    # batch() implemented later with metadata support for reverse()

    def reverse(self, entry_id, key):
        with self._lock:
            if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id <= 0:
                raise ValueError("Invalid entry id")
            if entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")

            existing = self._reserve_or_reject_idempotency(
                key, "reverse", (entry_id,)
            )
            if existing is not None:
                return existing

            # Snapshot for rollback.
            before_balances = dict(self._store.balances)
            before_entries_len = len(self._store.entries)
            before_requests = dict(self._store.requests)
            try:
                entry = self._store.entries[entry_id - 1]
                postings = entry["postings"]

                # Opening entries and reversal entries must raise ValueError.
                # We store a special marker in postings for reversals.
                if any(account is None for account, _ in postings):
                    raise ValueError("Cannot reverse opening entry")
                if entry.get("is_reversal"):
                    raise ValueError("Entry can be reversed only once")

                # Compute reversal postings by negating and reordering transfers.
                # We assume transfer/batch entries were created as balanced postings,
                # but to reverse direction/order correctly we need to reconstruct
                # the sequence of transfers from the batch/transfer entry.
                transfers = self._decode_entry_to_transfers(entry)
                # Reverse the order and direction.
                reversed_transfers = [(t[1], t[0], t[2]) for t in reversed(transfers)]

                # Validate and apply sequentially so later reversal transfer can use earlier received funds.
                for source, target, amount in reversed_transfers:
                    self._require_existing_account(source)
                    self._require_existing_account(target)
                    self._validate_transfer_args(source, target, amount)
                    if self._store.balances[source] < amount:
                        raise ValueError("Insufficient funds")
                    self._store.balances[source] -= amount
                    self._store.balances[target] += amount

                # Single balanced journal entry for entire reversal.
                net = {}
                for source, target, amount in reversed_transfers:
                    net[source] = net.get(source, 0) - amount
                    net[target] = net.get(target, 0) + amount
                reverse_postings = list(net.items())

                new_id = self._store.append(reverse_postings)
                # Mark as reversal entry so it cannot be reversed again.
                self._store.entries[new_id - 1]["is_reversal"] = True

                self._finalize_idempotency(key, new_id)
                return new_id
            except Exception:
                self._store.balances = before_balances
                del self._store.entries[before_entries_len:]
                self._store.requests = before_requests
                raise

    def _decode_entry_to_transfers(self, entry):
        """Decode a transfer or batch entry into a list of (source,target,amount).

        The ledger currently stores only net postings for batch entries, so we
        can't strictly reconstruct the original transfer list.

        To support reversal, we therefore re-encode transfer/batch entries with
        enough metadata at creation time.
        """
        if "transfers" in entry:
            return entry["transfers"]
        raise ValueError("Cannot reverse entry")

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

    # --- override append usage to include metadata while preserving old behavior ---

    def _append_with_transfers(self, postings, transfers=None, is_reversal=False):
        entry_id = self._store.append(postings)
        entry = self._store.entries[entry_id - 1]
        if transfers is not None:
            entry["transfers"] = transfers
        if is_reversal:
            entry["is_reversal"] = True
        return entry_id

    # Patch transfer/batch to use _append_with_transfers

    def transfer(self, source, target, amount, key):  # type: ignore[override]
        payload = (source, target, amount)
        with self._lock:
            existing = self._reserve_or_reject_idempotency(key, "transfer", payload)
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

                self._store.balances[source] -= amount
                self._store.balances[target] += amount
                entry_id = self._append_with_transfers(
                    [(source, -amount), (target, amount)],
                    transfers=[(source, target, amount)],
                )

                self._finalize_idempotency(key, entry_id)
                return entry_id
            except Exception:
                self._store.balances = before_balances
                del self._store.entries[before_entries_len:]
                self._fail_idempotency(key)
                raise

    def batch(self, transfers, key):  # type: ignore[override]
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")

            payload = tuple(tuple(t) for t in transfers)
            existing = self._reserve_or_reject_idempotency(key, "batch", payload)
            if existing is not None:
                return existing

            try:
                before_balances = dict(self._store.balances)
                before_entries_len = len(self._store.entries)
                before_requests = dict(self._store.requests)

                for source, target, amount in transfers:
                    self._require_existing_account(source)
                    self._require_existing_account(target)
                    self._validate_transfer_args(source, target, amount)
                    if self._store.balances[source] < amount:
                        raise ValueError("Insufficient funds")
                    self._store.balances[source] -= amount
                    self._store.balances[target] += amount

                net = {}
                for source, target, amount in transfers:
                    net[source] = net.get(source, 0) - amount
                    net[target] = net.get(target, 0) + amount
                postings = list(net.items())

                entry_id = self._append_with_transfers(
                    postings, transfers=list(transfers)
                )

                self._finalize_idempotency(key, entry_id)
                return entry_id
            except Exception:
                self._store.balances = before_balances
                del self._store.entries[before_entries_len:]
                self._store.requests = before_requests
                raise
