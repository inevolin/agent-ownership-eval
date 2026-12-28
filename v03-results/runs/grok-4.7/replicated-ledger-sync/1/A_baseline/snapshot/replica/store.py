import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order

class Store:
    def __init__(self):
        self.events = {}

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
            pending[key] = event
        self._assert_undo_graph({**self.events, **pending})
        self.events.update(pending)

    def _assert_undo_graph(self, events):
        visiting = set()
        visited = set()

        def walk(event_id):
            event = events.get(event_id)
            if event is None or event["kind"] != "undo":
                return
            if event_id in visiting:
                raise ValueError("Undo cycle")
            if event_id in visited:
                return
            visiting.add(event_id)
            target = events.get(event["ref"])
            if target is not None and target["kind"] == "reset":
                raise ValueError("Cannot undo reset")
            walk(event["ref"])
            visiting.remove(event_id)
            visited.add(event_id)

        for event_id, event in events.items():
            if event["kind"] == "undo":
                walk(event_id)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
