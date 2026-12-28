import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order

class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = pending.get(key)
            if old is None:
                old = self.events.get(key)
            if old is None:
                old = self.tombstones.get(key)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        self._assert_undo_graph({**self.events, **pending})
        self.events.update(pending)

    def _lookup(self, events, event_id):
        found = events.get(event_id)
        if found is None:
            found = self.tombstones.get(event_id)
        return found

    def _assert_undo_graph(self, events):
        visiting = set()
        visited = set()

        def walk(event_id):
            event = self._lookup(events, event_id)
            if event is None or event["kind"] != "undo":
                return
            if event_id in visiting:
                raise ValueError("Undo cycle")
            if event_id in visited:
                return
            visiting.add(event_id)
            target = self._lookup(events, event["ref"])
            if target is not None and target["kind"] == "reset":
                raise ValueError("Cannot undo reset")
            walk(event["ref"])
            visiting.remove(event_id)
            visited.add(event_id)

        for event_id, event in list(events.items()) + list(self.tombstones.items()):
            if event["kind"] == "undo":
                walk(event_id)

    def compact(self, ids):
        for event_id in ids:
            event = self.events.pop(event_id, None)
            if event is not None:
                self.tombstones[event_id] = event

    def known(self):
        return list(self.events.values()) + list(self.tombstones.values())

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
