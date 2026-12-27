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

            # Idempotency is not specified for open; keep behavior straightforward.
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def _validate_transfer_common(self, source, target, amount):
        if source == target:
            raise ValueError("Source and target must be different")
        validate_amount(amount)
        self._require_account(source)
        self._require_account(target)

    def _payload_for(self, op, transfers, source=None, target=None, amount=None):
        # Used to validate idempotency key re-use.
        if op == "transfer":
            return (source, target, amount)
        return tuple(transfers)

    def transfer(self, source, target, amount, key):
        with self._lock:
            # Validate idempotency key contract.
            op = "transfer"
            payload = self._payload_for(op, None, source=source, target=target, amount=amount)

            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != op or prev_payload != payload:
                    raise ValueError("Idempotency key used with different request")
                return entry_id

            # Do not reserve key until we know the operation will succeed.
            self._validate_transfer_common(source, target, amount)

            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")

            # Apply as a single journal entry, ensuring atomicity.
            # We rely on the storage lock to prevent concurrent partial updates.
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])

            # Record idempotency mapping only after success.
            self._store.requests[key] = (op, payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")

            # Validate transfers list payload up-front for idempotency correctness.
            # (Also validate amount types etc. in order during execution.)
            op = "batch"
            payload = tuple(transfers)

            if key in self._store.requests:
                prev_op, prev_payload, entry_id = self._store.requests[key]
                if prev_op != op or prev_payload != payload:
                    raise ValueError("Idempotency key used with different request")
                return entry_id

            # We must ensure all-or-nothing, including no journal entries.
            # Perform speculative checks and updates; rollback on failure.
            snapshot_balances = dict(self._store.balances)
            snapshot_entries_len = len(self._store.entries)

            try:
                last_entry_id = None
                for source, target, amount in transfers:
                    self._validate_transfer_common(source, target, amount)

                    if self._store.balances[source] < amount:
                        raise ValueError("Insufficient funds")

                    self._store.balances[source] -= amount
                    self._store.balances[target] += amount

                    # Create a provisional posting set for each transfer.
                    last_entry_id = self._store.append(
                        [(source, -amount), (target, amount)]
                    )

                # Batch must be a single journal entry, not N entries.
                # The simplest correct approach: rollback N provisional entries and
                # replace with one combined entry.
                combined_postings = []
                for entry in self._store.entries[snapshot_entries_len:]:
                    combined_postings.extend(entry["postings"])

                # Roll back to before batch.
                self._store.balances = snapshot_balances
                self._store.entries = self._store.entries[:snapshot_entries_len]

                # Re-apply atomically as one entry.
                # Balances currently in snapshot_balances; re-run transfers in order.
                # (We know validation passed earlier, so this should not fail.)
                postings_for_entry = []
                balances = dict(snapshot_balances)
                for source, target, amount in transfers:
                    balances[source] -= amount
                    balances[target] += amount
                    postings_for_entry.append((source, -amount))
                    postings_for_entry.append((target, amount))

                self._store.balances = balances
                entry_id = self._store.append(postings_for_entry)

                self._store.requests[key] = (op, payload, entry_id)
                return entry_id

            except Exception:
                # Roll back balances and entries; do not reserve key.
                self._store.balances = snapshot_balances
                self._store.entries = self._store.entries[:snapshot_entries_len]
                raise

    def balance(self, account):
        with self._lock:
            self._require_account(account)
            # External account None is not accessible (balance should raise KeyError).
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            # Return a consistent copy.
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
