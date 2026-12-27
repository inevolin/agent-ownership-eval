from __future__ import annotations

import threading

from .models import copy_entry, validate_amount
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
            entry_id = self._store.append(
                [(account, initial), (None, -initial)],
                entry_meta={"type": "open", "payload": (account, initial), "reversed": False},
            )
            self._store.balances[account] = initial
            return entry_id

    def _validate_transfer_args(self, source, target, amount):
        validate_amount(amount)
        if source == target:
            raise ValueError("Source and target must differ")

    def _ensure_known_accounts(self, *accounts):
        for acct in accounts:
            if acct not in self._store.balances:
                raise KeyError(acct)

    def _reserve_idempotency(self, key, op, payload, entry_id):
        # Caller holds lock.
        existing = self._store.requests.get(key)
        if existing is not None:
            prev_op, prev_payload, prev_entry_id = existing
            if prev_op != op or prev_payload != payload:
                raise ValueError("Idempotency key reuse with different payload")
            return prev_entry_id
        self._store.requests[key] = (op, payload, entry_id)
        return entry_id

    def transfer(self, source, target, amount, key):
        self._validate_transfer_args(source, target, amount)

        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                op, payload, entry_id = existing
                if op != "transfer" or payload != (source, target, amount):
                    raise ValueError("Idempotency key reuse with different payload")
                return entry_id

            self._ensure_known_accounts(source, target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            postings = [(source, -amount), (target, amount)]
            # Apply under lock.
            self._store.balances[source] -= amount
            self._store.balances[target] += amount

            entry_id = self._store.append(
                postings,
                entry_meta={"type": "transfer", "payload": (source, target, amount), "reversed": False},
            )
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

            # Compute on a copy to guarantee atomicity.
            balances = dict(self._store.balances)
            for source, target, amount in validated:
                if source not in balances:
                    raise KeyError(source)
                if target not in balances:
                    raise KeyError(target)
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                # Allows later transfers to use earlier funds in the same batch.
                balances[source] -= amount
                balances[target] += amount

            # Commit.
            self._store.balances = balances

            net = {}
            for source, target, amount in validated:
                net[source] = net.get(source, 0) - amount
                net[target] = net.get(target, 0) + amount

            postings = [(acct, delta) for acct, delta in net.items() if delta != 0]
            entry_id = self._store.append(
                postings,
                entry_meta={"type": "batch", "payload": tuple(validated), "reversed": False},
            )

            self._store.requests[key] = (
                "batch",
                tuple(validated),
                entry_id,
            )
            return entry_id

    def reverse(self, entry_id, key):
        # Validate entry id first (must be a positive integer).
        validate_amount(entry_id, allow_zero=False)  # also enforces non-bool int

        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                op, payload, prev_entry_id = existing
                if op != "reverse" or payload != (entry_id,):
                    raise ValueError("Idempotency key reuse with different payload")
                return prev_entry_id

            if entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")

            original = self._store.entries[entry_id - 1]

            # Prevent reversing the same entry twice.
            if self._store.entry_meta.get(entry_id, {}).get("reversed"):
                raise ValueError("Entry already reversed")

            meta = self._store.entry_meta.get(entry_id)
            if meta is None or meta.get("type") not in ("transfer", "batch"):
                raise ValueError("Unknown or non-reversible entry")

            if meta["type"] == "transfer":
                transfers = [meta["payload"]]
            else:
                transfers = list(meta["payload"])  # original ordered list

            reversed_transfers = [(tgt, src, amt) for (src, tgt, amt) in reversed(transfers)]

            # Compute balances with atomic failure.
            balances = dict(self._store.balances)
            for source, target, amount in reversed_transfers:
                if source not in balances or target not in balances:
                    # accounts should exist, but still keep contract.
                    raise KeyError(source)
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                balances[source] -= amount
                balances[target] += amount

            # Commit.
            self._store.balances = balances

            net = {}
            for source, target, amount in reversed_transfers:
                net[source] = net.get(source, 0) - amount
                net[target] = net.get(target, 0) + amount
            postings = [(acct, delta) for acct, delta in net.items() if delta != 0]
            new_entry_id = self._store.append(postings, entry_meta={"type": "reverse", "payload": (entry_id,), "reversed": False})

            # Mark original as reversed.
            self._store.entry_meta[entry_id]["reversed"] = True

            # Reserve idempotency key after success.
            self._store.requests[key] = (
                "reverse",
                (entry_id,),
                new_entry_id,
            )
            return new_entry_id

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
