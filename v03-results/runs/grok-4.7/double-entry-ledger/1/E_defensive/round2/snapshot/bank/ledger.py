"""Thread-safe double-entry ledger.

Every public method acquires the same lock and either completes fully or
leaves balances, journal entries, and idempotency records unchanged.

Assumptions:
- Account identifiers are hashable and immutable. None is reserved for the
  external clearing account and is never stored in the customer balance map.
- Opening amounts are nonnegative integers. Transfer amounts are positive
  integers. Booleans are rejected even though bool is a subclass of int.
- Idempotency keys are hashable. They are shared by transfer, batch, and
  reverse. A key is recorded only after the operation has been published.
- A transfer payload is (source, target, amount). A batch payload is a tuple
  of those triples in submission order. Equality of that normalized payload
  decides whether a repeated key is a replay or a conflict.
- Batch postings keep one balanced pair per transfer, in order, rather than
  netting accounts. The pair list sums to zero and preserves the audit trail.
- Readers receive copies: snapshot is a new dict, journal entries are deep
  copies, and balance returns an immutable int.
"""

import threading

from .models import copy_entry, validate_amount
from .storage import Storage

# Operation names stored with idempotency records. Transfer and batch share
# one key space, so the operation is part of the identity of a request.
_TRANSFER = "transfer"
_BATCH = "batch"
_REVERSE = "reverse"
_OPEN = "open"


class Ledger:
    """In-memory double-entry ledger with atomic, idempotent transfers."""

    def __init__(self):
        self._store = Storage()
        # One lock covers reads and writes so each public call is atomic.
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        """Create an account and record its opening balance.

        The opening is a balanced journal entry against the external account:
        the new account receives +initial and None receives -initial. An
        opening of zero is still recorded. Duplicate accounts raise ValueError
        and do not append another entry.

        Assumptions:
        - None cannot be opened; it is the external account.
        - initial must be a nonnegative integer and not a boolean.
        - This method is not idempotent; it takes no idempotency key.
        """
        with self._lock:
            self._validate_new_account(account)
            validate_amount(initial, allow_zero=True)
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            balances = dict(self._store.balances)
            balances[account] = initial
            # Spec order: customer account first, external account second.
            self._store.commit_entry(
                balances,
                [(account, initial), (None, -initial)],
                kind=_OPEN,
            )

    def transfer(self, source, target, amount, key):
        """Move amount from source to target. Return the journal entry id.

        The movement is one journal entry with postings (source, -amount) and
        (target, amount). Repeating the same key and payload returns the
        original id and does not move funds again.
        """
        with self._lock:
            payload = self._parse_transfer(source, target, amount)
            replay = self._lookup_idempotency(key, _TRANSFER, payload)
            if replay is not None:
                return replay
            self._require_account(source)
            self._require_account(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            balances = dict(self._store.balances)
            balances[source] -= amount
            balances[target] += amount
            return self._store.commit_entry(
                balances,
                [(source, -amount), (target, amount)],
                (key, _TRANSFER, payload),
                kind=_TRANSFER,
            )

    def batch(self, transfers, key):
        """Apply transfers atomically as one journal entry.

        Transfers are validated in order against a running balance, so a later
        transfer may spend funds received earlier in the same batch. An empty
        batch is invalid. On success the entry id is returned. A repeated key
        with the same payload returns that id without applying the batch again.
        """
        with self._lock:
            payload = self._parse_batch(transfers)
            replay = self._lookup_idempotency(key, _BATCH, payload)
            if replay is not None:
                return replay
            balances = dict(self._store.balances)
            postings = []
            for source, target, amount in payload:
                # Existence is checked here, in submission order, so an earlier
                # unknown account is reported before a later funds error.
                self._require_account(source)
                self._require_account(target)
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                balances[source] -= amount
                balances[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            return self._store.commit_entry(
                balances,
                postings,
                (key, _BATCH, payload),
                kind=_BATCH,
            )

    def reverse(self, entry_id, key):
        """Reverse a transfer or batch entry. Return the new journal entry id.

        The original transfers are applied again in reverse order with each
        direction swapped. Postings stay in the ledger's transfer convention:
        the new source is debited first, then the new target is credited.
        A later reversed transfer may spend funds received earlier in the same
        reversal. If any account lacks funds, the reversal fails atomically.

        Opening entries, reversal entries, unknown ids, and entries that were
        already reversed raise ValueError. Repeating the same key and entry id
        returns the original reversal id. The key shares the transfer/batch
        idempotency space and is recorded only after a successful reversal.
        """
        with self._lock:
            payload = self._parse_entry_id(entry_id)
            replay = self._lookup_idempotency(key, _REVERSE, payload)
            if replay is not None:
                return replay
            self._require_reversible(payload)
            balances, postings = self._reversed_movements(payload)
            return self._store.commit_entry(
                balances,
                postings,
                (key, _REVERSE, payload),
                kind=_REVERSE,
                reverses=payload,
            )

    def balance(self, account):
        """Return the current balance of a customer account.

        The external account is not accessible. Unknown accounts, including
        None, raise KeyError. The returned int is immutable, so it is a
        consistent copy of the value observed under the lock.
        """
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        """Return a consistent copy of all customer balances.

        The external account is omitted. The dict is a new object, so later
        ledger updates and caller mutations do not alias internal state.
        """
        with self._lock:
            return {
                account: amount
                for account, amount in self._store.balances.items()
                if account is not None
            }

    def journal(self):
        """Return a consistent deep copy of the journal.

        Entry ids start at 1 and increase by one for each successful opening,
        transfer, or batch. Failed operations are not recorded.
        """
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _parse_entry_id(self, entry_id):
        """Return an entry id if it is a positive integer and not a boolean.

        Existence is checked later so a replay can be recognized from the
        idempotency key before state-dependent failures. Called only while
        the ledger lock is held.
        """
        if isinstance(entry_id, bool) or not isinstance(entry_id, int) or entry_id < 1:
            raise ValueError("Invalid entry")
        return entry_id

    def _require_reversible(self, entry_id):
        """Raise ValueError unless entry_id is an unreversed transfer or batch.

        Called only while the ledger lock is held, after an idempotent replay
        has already been returned.
        """
        if entry_id > len(self._store.entries) or entry_id > len(self._store.kinds):
            raise ValueError("Unknown entry")
        kind = self._store.kinds[entry_id - 1]
        if kind not in (_TRANSFER, _BATCH):
            raise ValueError("Entry cannot be reversed")
        if entry_id in self._store.reversed_entries:
            raise ValueError("Entry already reversed")

    def _reversed_movements(self, entry_id):
        """Build balances and postings that undo entry_id's transfers.

        Transfers are recovered as consecutive posting pairs, then applied in
        reverse order with source and target swapped. Insufficient funds raise
        ValueError before any state is published.
        """
        postings = self._store.entries[entry_id - 1]["postings"]
        if len(postings) % 2 != 0:
            raise ValueError("Entry cannot be reversed")
        transfers = []
        for index in range(0, len(postings), 2):
            source, source_delta = postings[index]
            target, target_delta = postings[index + 1]
            amount = -source_delta
            if (
                source is None
                or target is None
                or isinstance(amount, bool)
                or not isinstance(amount, int)
                or amount < 1
                or target_delta != amount
            ):
                raise ValueError("Entry cannot be reversed")
            transfers.append((source, target, amount))

        balances = dict(self._store.balances)
        reversed_postings = []
        for source, target, amount in reversed(transfers):
            # Direction swap: the original target pays the original source.
            new_source, new_target = target, source
            if new_source not in balances or new_target not in balances:
                raise ValueError("Insufficient funds")
            if balances[new_source] < amount:
                raise ValueError("Insufficient funds")
            balances[new_source] -= amount
            balances[new_target] += amount
            reversed_postings.append((new_source, -amount))
            reversed_postings.append((new_target, amount))
        return balances, reversed_postings

    def _validate_new_account(self, account):
        """Reject the external account and unhashable identifiers.

        Called only while the ledger lock is held. Membership tests also
        reject unhashable values, but checking first keeps the error stable
        and avoids depending on dict error text.
        """
        if account is None:
            raise ValueError("Invalid account")
        try:
            hash(account)
        except TypeError:
            raise ValueError("Invalid account") from None

    def _parse_transfer(self, source, target, amount):
        """Validate one transfer and return its immutable payload.

        Amount and identity are structural checks. Account existence and
        funds are intentionally not checked here so an idempotent replay can
        be recognized before state-dependent failures.
        """
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical source and target")
        return (source, target, amount)

    def _parse_batch(self, transfers):
        """Normalize a batch into a tuple of transfer payloads.

        Assumptions:
        - A batch is a non-string iterable of (source, target, amount) items.
        - Generators are accepted and consumed once.
        - Strings and bytes are rejected so they are not iterated as transfers.
        - An empty iterable is invalid.
        - Each item is checked in order. Structural errors raise before any
          balance is consulted.
        """
        if transfers is None or isinstance(transfers, (str, bytes, bytearray)):
            raise ValueError("Invalid batch")
        try:
            items = list(transfers)
        except TypeError:
            raise ValueError("Invalid batch") from None
        if not items:
            raise ValueError("Empty batch")

        parsed = []
        for item in items:
            if isinstance(item, (str, bytes, bytearray)) or not _is_triple(item):
                raise ValueError("Invalid transfer")
            source, target, amount = item[0], item[1], item[2]
            parsed.append(self._parse_transfer(source, target, amount))
        return tuple(parsed)

    def _lookup_idempotency(self, key, operation, payload):
        """Return a prior entry id, or None if this key is unused.

        A matching operation and payload is a replay. Any other stored use of
        the key is a conflict. The key is not reserved when this returns None;
        the caller records it only after a successful commit.

        Called only while the ledger lock is held.
        """
        try:
            hash(key)
        except TypeError:
            raise ValueError("Invalid idempotency key") from None
        if key not in self._store.requests:
            return None
        prior_operation, prior_payload, entry_id = self._store.requests[key]
        if prior_operation == operation and prior_payload == payload:
            return entry_id
        raise ValueError("Idempotency key reused with a different operation or payload")

    def _require_account(self, account):
        """Raise KeyError if account is not an opened customer account.

        None is unknown unless it was somehow stored, which open() forbids.
        Called only while the ledger lock is held, after structural validation.
        """
        if account not in self._store.balances:
            raise KeyError(account)


def _is_triple(item):
    """Return True if item is a non-string sequence of exactly three values."""
    try:
        return len(item) == 3
    except TypeError:
        return False
