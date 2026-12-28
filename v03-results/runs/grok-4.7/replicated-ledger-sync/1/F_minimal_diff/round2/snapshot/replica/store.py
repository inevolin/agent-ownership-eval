import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order

def check_undo_graph(events, tombstones=None):
    tombstones = tombstones or {}
    refs = {}
    for event in events.values():
        if event["kind"] != "undo":
            continue
        target = events.get(event["ref"])
        if target is None:
            target = tombstones.get(event["ref"])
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
        self.tombstones = {}
        self.knowledge = set()
        self.max_lamport = 0
        self.max_counter = {}

    def _lookup(self, key, pending):
        if key in pending:
            return pending[key]
        if key in self.events:
            return self.events[key]
        return self.tombstones.get(key)

    def _observe(self, events):
        for event in events:
            self.max_lamport = max(self.max_lamport, event["lamport"])
            node = event["node"]
            self.max_counter[node] = max(self.max_counter.get(node, 0), event["counter"])
            self.knowledge.add(event["id"])
            self.knowledge.update(event.get("seen") or [])

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = self._lookup(key, pending)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            combined = dict(self.events)
            combined.update(pending)
            check_undo_graph(combined, self.tombstones)
            self.events.update(pending)
            self._observe(pending.values())

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

    def compact(self):
        from .state import redundant_delta
        live = list(self.events.values())
        drop = [event for event in live if redundant_delta(event, live)]
        for event in drop:
            self.tombstones[event["id"]] = event
            del self.events[event["id"]]
            self.knowledge.add(event["id"])
            self.knowledge.update(event.get("seen") or [])
