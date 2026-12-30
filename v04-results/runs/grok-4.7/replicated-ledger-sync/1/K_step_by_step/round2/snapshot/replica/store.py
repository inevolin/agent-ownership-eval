import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order

class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}
        self.max_lamport = 0
        self.max_counter = {}
        self.before_commit = None

    def _note(self, event):
        lamport = event["lamport"]
        if lamport > self.max_lamport:
            self.max_lamport = lamport
        node = event["node"]
        counter = event["counter"]
        if counter > self.max_counter.get(node, 0):
            self.max_counter[node] = counter

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = pending.get(key, self.events.get(key))
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            tombstone = self.tombstones.get(key)
            if tombstone is not None:
                if tombstone != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending and self.before_commit is not None:
            self.before_commit(self.events, pending)
        for event in pending.values():
            self._note(event)
        self.events.update(pending)

    def drop(self, event_ids):
        for event_id in event_ids:
            event = self.events.get(event_id)
            if event is None:
                continue
            self.tombstones[event_id] = canonical(event)
            self._note(event)
            del self.events[event_id]

    def known_ids(self):
        return sorted(set(self.events) | set(self.tombstones))

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
