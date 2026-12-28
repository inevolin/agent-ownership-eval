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
        combined = dict(self.events)
        combined.update(pending)
        _check_undo_graph(combined.values())
        self.events.update(pending)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))


def _check_undo_graph(events):
    by_id = {event["id"]: event for event in events}
    for event in by_id.values():
        if event["kind"] != "undo":
            continue
        target = by_id.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")
    color = {}

    def visit(event_id):
        state = color.get(event_id, 0)
        if state == 1:
            raise ValueError("Undo cycle")
        if state == 2:
            return
        color[event_id] = 1
        event = by_id.get(event_id)
        if event is not None and event["kind"] == "undo":
            visit(event["ref"])
        color[event_id] = 2

    for event_id in by_id:
        visit(event_id)
