"""Event store with atomic, conflict-aware merges."""

import copy

from .errors import ConflictError
from .ordering import order
from .state import assert_undo_graph
from .validation import canonical, validate


class Store:
    """In-memory set of events keyed by id.

    Callers never receive live references to stored dictionaries.
    """

    def __init__(self):
        self.events = {}

    def merge(self, events):
        """Merge an iterable of events atomically.

        Identical duplicates are ignored. A repeated id with different
        content raises ``ConflictError``. Schema errors raise ``ValueError``.
        Nothing is stored if any event in the batch fails.
        """
        pending = {}
        # Materialize first so a generator cannot be partially consumed
        # after a failure, and so input objects cannot mutate stored state.
        incoming = [copy.deepcopy(event) for event in events]
        for event in incoming:
            validate(event)
            key = event["id"]
            old = pending.get(key, self.events.get(key))
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            # Combined graph includes already stored events. A cycle or an
            # undo of a reset rejects the entire batch.
            assert_undo_graph(list(self.events.values()) + list(pending.values()))
        # Commit only after the whole batch validates.
        self.events.update(pending)

    def all(self):
        """Return a detached, canonically ordered copy of every event."""
        return copy.deepcopy(sorted(self.events.values(), key=order))
