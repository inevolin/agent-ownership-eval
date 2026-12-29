import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order
from .state import removable_ids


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
        combined = dict(self.events)
        combined.update(pending)
        _assert_undo_graph(combined.values())
        self.events.update(pending)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

    def observed_events(self):
        return list(self.events.values()) + list(self.tombstones.values())

    def known_ids(self):
        return set(self.events) | set(self.tombstones)

    def compact(self):
        for event_id in removable_ids(list(self.events.values())):
            self.tombstones[event_id] = self.events.pop(event_id)

    def history_size(self):
        return len(self.events)


def _assert_undo_graph(events):
    by_id = {event["id"]: event for event in events}
    for event in events:
        if event["kind"] != "undo":
            continue
        seen = set()
        current = event
        while current is not None and current.get("kind") == "undo":
            if current["id"] in seen:
                raise ValueError("Undo cycle")
            seen.add(current["id"])
            target = by_id.get(current["ref"])
            if target is not None and target["kind"] == "reset":
                raise ValueError("Cannot undo reset")
            current = target
