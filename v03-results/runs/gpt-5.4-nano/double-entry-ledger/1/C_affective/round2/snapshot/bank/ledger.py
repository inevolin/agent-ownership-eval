import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        # Global lock to keep all public operations atomic and thread-safe.
        self._lock = threading.RLock()

    def _require_account(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _validate_open(self, account, initial):
        if account in self._store.balances:
            raise ValueError("Account already exists")
        validate_amount(initial, allow_zero=True)

    def open(self, account, initial=0):
        """Open a new account with an initial balance.

        This records a single balanced journal entry posting +initial to the new
        account and -initial to the special external account None.
        """
        with self._lock:
            self._validate_open(account, initial)

            # Opening is not part of the idempotency contract.
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def _validate_transfer_common(self, source, target, amount):
        if source == target:
            raise ValueError("Source and target must be different")
        validate_amount(amount)
        self._require_account(source)
        self._require_account(target)

    def _payload_for(self, op, transfers, source=None, target=None, amount=None):
        if op == "transfer":
            return (source, target, amount)
        return tuple(transfers)

    def _apply_transfer_postings(self, balances, postings, source, target, amount):
        # Assumes validation and sufficient funds already checked.
        balances[source] -= amount
        balances[target] += amount
        postings.append((source, -amount))
        postings.append((target, amount))

    def transfer(self, source, target, amount, key):
        with self._lock:
            op = "transfer"
            payload = self._payload_for(op, None, source=source, target=target, amount=amount)

            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != op or prev_payload != payload:
                    raise ValueError("Idempotency key used with different request")
                return entry_id

            self._validate_transfer_common(source, target, amount)

            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])

            self._store.requests[key] = (op, payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")

            op = "batch"
            payload = tuple(transfers)

            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != op or prev_payload != payload:
                    raise ValueError("Idempotency key used with different request")
                return entry_id

            snapshot_balances = dict(self._store.balances)
            snapshot_entries_len = len(self._store.entries)

            try:
                # Reconcile everything into a single entry.
                balances = dict(self._store.balances)
                postings_for_entry = []

                for source, target, amount in transfers:
                    self._validate_transfer_common(source, target, amount)
                    if balances[source] < amount:
                        raise ValueError("Insufficient funds")
                    self._apply_transfer_postings(balances, postings_for_entry, source, target, amount)

                # Commit atomically.
                self._store.balances = balances
                entry_id = self._store.append(postings_for_entry)

                self._store.requests[key] = (op, payload, entry_id)
                return entry_id
            except Exception:
                self._store.balances = snapshot_balances
                self._store.entries = self._store.entries[:snapshot_entries_len]
                raise

    def reverse(self, entry_id, key):
        with self._lock:
            # Idempotency handling.
            op = "reverse"

            if key in self._store.requests:
                prev_op, prev_payload, prev_entry_id = self._store.requests[key]
                if prev_op != op or prev_payload != (entry_id,):
                    raise ValueError("Idempotency key used with different request")
                return prev_entry_id

            # Validate entry id.
            if not isinstance(entry_id, int) or entry_id < 1:
                raise ValueError("Invalid entry id")
            if entry_id > len(self._store.entries):
                raise ValueError("Unknown entry id")

            original_entry = self._store.entries[entry_id - 1]
            if original_entry is None:
                raise ValueError("Unknown entry id")

            # Determine if already reversed.
            reversed_marker = (op, entry_id)
            # We keep reversal usage in requests mapping; additionally track via a set.
            if not hasattr(self._store, "reversed_entry_ids"):
                self._store.reversed_entry_ids = set()
            if entry_id in self._store.reversed_entry_ids:
                raise ValueError("Entry already reversed")

            # Reverse only transfer or batch entries.
            # Opening entries have a posting against None.
            postings = original_entry["postings"]
            if any(acct is None for acct, _ in postings):
                raise ValueError("Cannot reverse opening entry")

            # Build transfers from postings: postings list is sequence of (-amt) then (+amt) per transfer.
            # For batch: created in order as source -amount, target +amount.
            # For transfer: exactly two postings.
            if len(postings) % 2 != 0:
                raise ValueError("Invalid entry postings")

            transfers = []
            for i in range(0, len(postings), 2):
                a1, d1 = postings[i]
                a2, d2 = postings[i + 1]
                if d1 >= 0 or d2 <= 0 or a1 is None or a2 is None or (d1 + d2) != 0:
                    # This should not happen for our own ledger, but guard anyway.
                    raise ValueError("Invalid entry postings")
                amount = -d1
                transfers.append((a1, a2, amount))

            # Apply reversal atomically: reverse order and direction.
            snapshot_balances = dict(self._store.balances)
            snapshot_entries_len = len(self._store.entries)

            try:
                balances = dict(self._store.balances)
                reverse_postings = []

                for source, target, amount in reversed(transfers):
                    # Reverse direction: target -> source of same amount.
                    if balances[target] < amount:
                        raise ValueError("Insufficient funds")
                    balances[target] -= amount
                    balances[source] += amount
                    reverse_postings.append((target, -amount))
                    reverse_postings.append((source, amount))

                self._store.balances = balances
                new_entry_id = self._store.append(reverse_postings)

                self._store.reversed_entry_ids.add(entry_id)
                self._store.requests[key] = (op, (entry_id,), new_entry_id)
                return new_entry_id
            except Exception:
                self._store.balances = snapshot_balances
                self._store.entries = self._store.entries[:snapshot_entries_len]
                raise

    def balance(self, account):
        with self._lock:
            self._require_account(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
