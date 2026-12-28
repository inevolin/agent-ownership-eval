"""In-memory ledger state.

Storage is intentionally not thread-safe on its own. Ledger holds a lock
across every read and write so callers always observe a consistent state.

Assumptions:
- Customer balances never include the external account (None).
- Journal entry ids are derived from the entry count and therefore stay
  consecutive as long as entries are only appended.
- Idempotency records are stored as (operation, payload, entry_id). The
  payload is treated as an immutable value object owned by the ledger.
- Entry kinds and the set of reversed entry ids are published in the same
  assignment as balances, the journal, and idempotency records.
"""


class Storage:
    """Hold balances, journal entries, and idempotency records."""

    def __init__(self):
        # account -> nonnegative integer balance. None is never a key.
        self.balances = {}
        # Append-only journal. Each entry is {"id": int, "postings": [(account, delta), ...]}.
        self.entries = []
        # Parallel to entries. Values are "open", "transfer", "batch", or "reverse".
        # Not part of the public journal dict.
        self.kinds = []
        # Entry ids that have already been successfully reversed.
        self.reversed_entries = set()
        # idempotency key -> (operation, payload, entry_id)
        self.requests = {}

    def append(self, postings):
        """Append one journal entry and return its id.

        Postings are copied so a caller cannot mutate the stored entry by
        retaining the input list. This method does not update balances or
        idempotency records; prefer commit_entry for a published operation.
        """
        entry = {
            "id": len(self.entries) + 1,
            "postings": [(account, delta) for account, delta in postings],
        }
        self.entries.append(entry)
        self.kinds.append(None)
        return entry["id"]

    def commit_entry(self, balances, postings, idempotency=None, kind=None, reverses=None):
        """Publish balances, one journal entry, and an optional idempotency record.

        All new objects are built before any attribute is replaced. If
        preparation fails, the previously published state is left untouched.

        Assumptions:
        - `balances` is the complete customer-account map after the operation.
        - `postings` is a non-empty sequence of (account, delta) pairs that sums to zero.
        - `idempotency`, when given, is (key, operation, payload) and the key is hashable.
        - `kind` labels the entry for reversal rules and is not copied into the public entry.
        - `reverses`, when given, is an existing entry id marked reversed in this commit.
        """
        if balances is None:
            raise ValueError("Invalid balances")
        # Reject the external account if a caller accidentally included it.
        if None in balances:
            raise ValueError("Invalid account")

        normalized = []
        total = 0
        for posting in postings:
            if isinstance(posting, (str, bytes)) or not isinstance(posting, tuple) or len(posting) != 2:
                # Accept list pairs as well, but normalize to tuples.
                if isinstance(posting, (str, bytes)) or not _is_pair(posting):
                    raise ValueError("Invalid posting")
            account, delta = posting[0], posting[1]
            if isinstance(delta, bool) or not isinstance(delta, int):
                raise ValueError("Invalid amount")
            normalized.append((account, delta))
            total += delta
        if not normalized:
            raise ValueError("Empty postings")
        if total != 0:
            raise ValueError("Unbalanced postings")

        entry_id = len(self.entries) + 1
        entry = {"id": entry_id, "postings": normalized}
        new_entries = self.entries + [entry]
        # Copy so a later mutation of the caller's map cannot change history.
        new_balances = dict(balances)
        new_requests = dict(self.requests)
        new_kinds = list(self.kinds)
        new_kinds.append(kind)
        new_reversed = set(self.reversed_entries)
        if reverses is not None:
            new_reversed.add(reverses)
        if idempotency is not None:
            if not isinstance(idempotency, tuple) or len(idempotency) != 3:
                raise ValueError("Invalid idempotency record")
            key, operation, payload = idempotency
            # Hash before publishing. An unhashable key must not leave a partial commit.
            try:
                hash(key)
            except TypeError:
                raise ValueError("Invalid idempotency key") from None
            new_requests[key] = (operation, payload, entry_id)

        # Publish only after every new collection has been built successfully.
        self.entries = new_entries
        self.balances = new_balances
        self.requests = new_requests
        self.kinds = new_kinds
        self.reversed_entries = new_reversed
        return entry_id


def _is_pair(posting):
    """Return True if posting is a non-string sequence of length 2."""
    try:
        return len(posting) == 2 and not isinstance(posting, (str, bytes, bytearray))
    except TypeError:
        return False
