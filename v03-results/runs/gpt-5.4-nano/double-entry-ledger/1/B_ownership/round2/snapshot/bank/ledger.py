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

    def _apply_postings_atomically(self, postings):
        # postings are a list of (account, delta); posting against None is ignored.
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
            self._validate_open_account(account)
            # Opening creates an account with a nonnegative integer balance.
            validate_amount(initial, allow_zero=True)

            # Record opening as a single balanced journal entry against the special external account None.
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

            # Validate first so a failure changes no balances/entries.
            self._validate_transfer_payload(source, target, amount)

            postings = [(source, -amount), (target, amount)]
            entry_id = self._store.append(postings)
            self._apply_postings_atomically(postings)

            self._reserve_idempotency_on_success(key, "transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")

            payload = tuple(transfers)
            existing = self._idempotency_check("batch", payload, key)
            if existing is not None:
                return existing

            # Validate and simulate atomically.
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

            entry_id = self._store.append(postings)
            # Apply resulting balances.
            self._store.balances.update(simulated)

            self._reserve_idempotency_on_success(key, "batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            if not isinstance(entry_id, int) or entry_id <= 0:
                raise ValueError("Unknown entry id")

            # Idempotency check must happen before any mutation/reservation.
            # Reverse idempotency is tied to the original entry_id.
            payload = entry_id
            existing = self._idempotency_check("reverse", payload, key)
            if existing is not None:
                return existing

            if entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")

            original = self._store.entries[entry_id - 1]

            # Determine whether entry is reversible: must be either an opening entry or a reversal entry is not allowed.
            # Requirements: opening entries, reversal entries, and unknown entry ids raise ValueError.
            # We infer type by whether postings include None.
            postings = original.get("postings", [])
            has_external = any(acct is None for acct, _ in postings)
            if has_external:
                raise ValueError("Cannot reverse opening entry")

            if original.get("reversed", False):
                raise ValueError("Entry already reversed")

            # Original entry idempotency for reversal should be reserved only after successful atomic validation.
            # Reverse posting directions and order.
            reversed_transfers_postings = []
            # postings for transfer/batch are already in correct pair order; reversal requires reversing order of original transfers
            # and reversing each transfer's direction.
            # We reconstruct transfers from postings: (source,-a),(target,a) repeating.
            if len(postings) % 2 != 0:
                raise ValueError("Cannot reverse entry")

            transfers = []
            i = 0
            while i < len(postings):
                src, d1 = postings[i]
                tgt, d2 = postings[i + 1]
                # Ignore any (None, ...) because reversible entries should not have None.
                if src is None or tgt is None:
                    raise ValueError("Cannot reverse entry")
                # For transfer: src delta is negative, tgt delta positive.
                if not (isinstance(d1, int) and isinstance(d2, int) and d1 == -d2 and d1 < 0):
                    raise ValueError("Cannot reverse entry")
                amt = -d1
                transfers.append((src, tgt, amt))
                i += 2

            # Need to simulate sequentially in original transfer order.
            # For reversal, we process transfers in reverse order.
            simulated = dict(self._store.balances)
            for src, tgt, amt in reversed(transfers):
                # reversal of (src->tgt) is (tgt->src)
                from_acct = tgt
                to_acct = src
                if simulated[from_acct] < amt:
                    raise ValueError("Insufficient funds")
                simulated[from_acct] -= amt
                simulated[to_acct] += amt

            # Apply postings atomically after validation.
            for src, tgt, amt in reversed(transfers):
                # Add +amt to tgt (which becomes source in reversal) and -amt from src.
                # Original transfer postings: (src,-amt),(tgt,amt). Reversal should be (tgt,-amt),(src,amt).
                reversed_transfers_postings.append((tgt, -amt))
                reversed_transfers_postings.append((src, amt))

            new_entry_id = self._store.append(reversed_transfers_postings)
            self._apply_postings_atomically(reversed_transfers_postings)

            # Mark original as reversed.
            original["reversed"] = True

            self._reserve_idempotency_on_success(key, "reverse", payload, new_entry_id)
            return new_entry_id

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
