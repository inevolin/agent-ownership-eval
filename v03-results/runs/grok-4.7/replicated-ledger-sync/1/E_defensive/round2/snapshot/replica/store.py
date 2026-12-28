"""Event store with atomic, conflict-aware merges."""

import copy

from .errors import ConflictError
from .ordering import order
from .state import assert_undo_graph
from .validation import canonical, validate


class Store:
    """In-memory set of events keyed by id.

    Callers never receive live references to stored dictionaries.
    Compacted events are removed from the live set but remembered so a
    later reuse of their id still conflicts, and so a future reset still
    observes them.
    """

    def __init__(self):
        self.events = {}
        # id -> detached event, for history that compact() discarded.
        self.tombstones = {}
        self.max_lamport = 0
        self.max_counter = {}

    def _remember(self, event):
        self.max_lamport = max(self.max_lamport, event["lamport"])
        node = event["node"]
        self.max_counter[node] = max(self.max_counter.get(node, 0), event["counter"])

    def _known(self, key):
        if key in self.events:
            return self.events[key]
        return self.tombstones.get(key)

    def merge(self, events):
        """Merge an iterable of events atomically.

        Identical duplicates are ignored, including duplicates of events
        discarded by compaction. A repeated id with different content raises
        ``ConflictError``. Schema errors raise ``ValueError``. Nothing is
        stored if any event in the batch fails.
        """
        pending = {}
        # Materialize first so a generator cannot be partially consumed
        # after a failure, and so input objects cannot mutate stored state.
        incoming = [copy.deepcopy(event) for event in events]
        for event in incoming:
            validate(event)
            key = event["id"]
            old = pending.get(key)
            if old is None:
                old = self._known(key)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                # Still counts as observed for clocks if it was only a
                # tombstone created on this replica; maxima already recorded.
                continue
            pending[key] = event
        if pending:
            # Combined graph includes stored and compacted events. A cycle or
            # an undo of a reset rejects the entire batch.
            assert_undo_graph(
                list(self.events.values())
                + list(self.tombstones.values())
                + list(pending.values())
            )
        for event in pending.values():
            self._remember(event)
        # Commit only after the whole batch validates.
        self.events.update(pending)

    def observed_ids(self):
        """Ids this replica has ever accepted, including compacted ones."""
        return set(self.events) | set(self.tombstones)

    def bury(self, event_ids):
        """Drop live events that are no longer needed for projection.

        Their canonical content is retained for conflict checks.
        """
        for key in event_ids:
            event = self.events.pop(key, None)
            if event is not None:
                self.tombstones[key] = event

    def restore(self, event_ids):
        """Move compacted events back into the live set."""
        for key in event_ids:
            event = self.tombstones.pop(key, None)
            if event is not None and key not in self.events:
                self.events[key] = event

    def all(self):
        """Return a detached, canonically ordered copy of every event."""
        return copy.deepcopy(sorted(self.events.values(), key=order))
