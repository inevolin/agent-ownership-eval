import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order
from .state import assert_undo_graph, active_ids, discarded_ids, affected_skus


class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}

    def _lookup(self, key):
        if key in self.events:
            return self.events[key]
        return self.tombstones.get(key)

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = pending.get(key)
            if old is None:
                old = self._lookup(key)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            combined = list(self.events.values())
            combined.extend(self.tombstones.values())
            combined.extend(pending.values())
            assert_undo_graph(combined)
        self.events.update(pending)
        self._refresh()

    def _discard_map(self, events):
        active = active_ids(events)
        return {sku: discarded_ids(events, sku, active) for sku in self._skus(events)}

    def _skus(self, events):
        skus = set()
        for event in events:
            skus.update(affected_skus(event))
            if event["kind"] == "reset":
                skus.add(event["sku"])
        return skus

    def _still_redundant(self, event, events, cache):
        skus = affected_skus(event)
        if not skus:
            return False
        for sku in skus:
            if sku not in cache:
                cache[sku] = discarded_ids(events, sku)
            ids = cache[sku]
            if ids is None or event["id"] not in ids:
                return False
        return True

    def _refresh(self):
        if not self.tombstones:
            return
        events = list(self.events.values())
        cache = {}
        restore = [
            event for event in self.tombstones.values()
            if not self._still_redundant(event, events, cache)
        ]
        for event in restore:
            self.events[event["id"]] = event
            del self.tombstones[event["id"]]

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

    def known_ids(self):
        return set(self.events) | set(self.tombstones)

    def history_size(self):
        return len(self.events)

    def compact(self):
        events = list(self.events.values())
        cache = {}
        drop = [
            event for event in events
            if self._still_redundant(event, events, cache)
        ]
        for event in drop:
            self.tombstones[event["id"]] = event
            del self.events[event["id"]]
        return copy.deepcopy(drop)
