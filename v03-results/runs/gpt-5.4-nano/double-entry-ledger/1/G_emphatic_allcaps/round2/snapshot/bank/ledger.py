from __future__ import annotations

import threading
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from .models import copy_entry, validate_amount
from .storage import Storage


Postings = List[Tuple[Optional[Any], int]]
Transfer = Tuple[Any, Any, Any]


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.RLock()

    def _ensure_account_known(self, account: Any) -> None:
        if account not in self._store.balances:
            raise KeyError(account)

    def _validate_account_open(self, account: Any) -> None:
        if account is None:
            # external account is reserved internally
            raise ValueError("Invalid account")
        if account in self._store.balances:
            raise ValueError("Account already exists")

    def _validate_transfer_payload(self, source: Any, target: Any, amount: Any) -> None:
        if source == target:
            raise ValueError("Source and target must differ")
        validate_amount(amount)
        self._ensure_account_known(source)
        self._ensure_account_known(target)

    def open(self, account: Any, initial: int = 0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            self._validate_account_open(account)

            postings: Postings = [(account, initial), (None, -initial)]
            entry_id = self._store.append(postings)
            self._store.balances[account] = initial
            # record idempotency for open? Not specified; ignore.
            return entry_id

    def transfer(self, source: Any, target: Any, amount: int, key: Any):
        if key is None:
            # Treat as valid hashable key; do not restrict.
            pass

        # Validate upfront so failed ops don't reserve id.
        validate_amount(amount)
        if source == target:
            raise ValueError("Source and target must differ")

        with self._lock:
            self._ensure_account_known(source)
            self._ensure_account_known(target)

            # Idempotency handling
            op = "transfer"
            payload = (source, target, amount)
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing != (op, payload):
                    raise ValueError("Idempotency key reused with different payload")
                return self._store.journal_entry_ids[key]

            # Apply atomically on local copy.
            source_bal = self._store.balances[source]
            if source_bal < amount:
                raise ValueError("Insufficient funds")

            new_source = source_bal - amount
            new_target = self._store.balances[target] + amount

            # Reserve key only after validation succeeds.
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.balances[source] = new_source
            self._store.balances[target] = new_target
            self._store.requests[key] = (op, payload)
            self._store.journal_entry_ids[key] = entry_id
            return entry_id

    def batch(self, transfers: Iterable[Transfer], key: Any):
        # Must reject empty batch.
        transfers_list = list(transfers)
        if len(transfers_list) == 0:
            raise ValueError("Empty batch")

        # Validate payload up-front (so failed op doesn't reserve key)
        op = "batch"
        payload = tuple(transfers_list)
        for source, target, amount in transfers_list:
            if source == target:
                raise ValueError("Source and target must differ")
            validate_amount(amount)

        with self._lock:
            # Unknown accounts must raise KeyError.
            for source, target, _amount in transfers_list:
                self._ensure_account_known(source)
                self._ensure_account_known(target)

            existing = self._store.requests.get(key)
            if existing is not None:
                if existing != (op, payload):
                    raise ValueError("Idempotency key reused with different payload")
                return self._store.journal_entry_ids[key]

            # Simulate sequential application with balance updates.
            simulated: Dict[Any, int] = dict(self._store.balances)
            for source, target, amount in transfers_list:
                if simulated[source] < amount:
                    raise ValueError("Insufficient funds")
                simulated[source] -= amount
                simulated[target] += amount

            # Apply: single journal entry containing all postings.
            postings: Postings = []
            for source, target, amount in transfers_list:
                postings.append((source, -amount))
                postings.append((target, amount))

            entry_id = self._store.append(postings)
            self._store.balances.update(simulated)
            self._store.requests[key] = (op, payload)
            self._store.journal_entry_ids[key] = entry_id
            return entry_id

    def balance(self, account: Any):
        with self._lock:
            self._ensure_account_known(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
