import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order
from .state import ensure_undo_graph, fully_discarded

class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}

    def _known(self, key, pending):
        if key in pending:
            return pending[key]
        if key in self.events:
            return self.events[key]
        return self.tombstones.get(key)

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = self._known(key, pending)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            combined = dict(self.events)
            combined.update(pending)
            ensure_undo_graph(combined, self.tombstones)
        self.events.update(pending)
        return list(pending.values())

    def compact(self):
        current = list(self.events.values())
        removed = []
        for event in current:
            if fully_discarded(current, event):
                removed.append(event)
        for event in removed:
            self.events.pop(event["id"])
            self.tombstones[event["id"]] = event
        return removed

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
