import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order

def check_undo_graph(events):
    refs = {}
    for event in events.values():
        if event["kind"] != "undo":
            continue
        target = events.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        refs[event["id"]] = event["ref"]
    visiting = set()
    visited = set()

    def walk(node):
        if node in visiting:
            raise ValueError("Undo cycle")
        if node in visited or node not in refs:
            return
        visiting.add(node)
        walk(refs[node])
        visiting.remove(node)
        visited.add(node)

    for node in refs:
        walk(node)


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
        if pending:
            combined = dict(self.events)
            combined.update(pending)
            check_undo_graph(combined)
            self.events.update(pending)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
