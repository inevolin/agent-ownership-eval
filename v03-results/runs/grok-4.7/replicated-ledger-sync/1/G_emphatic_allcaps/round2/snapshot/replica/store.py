import copy
from .errors import ConflictError
from .validation import validate, canonical, assert_undo_graph
from .ordering import order
from .state import winning_resets, effects_discarded

class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}
        self.observed = set()
        self.max_lamport = 0
        self.max_counter = {}

    def _note(self, event):
        self.observed.add(event["id"])
        if event["lamport"] > self.max_lamport:
            self.max_lamport = event["lamport"]
        node = event["node"]
        if event["counter"] > self.max_counter.get(node, 0):
            self.max_counter[node] = event["counter"]

    def merge(self, events):
        pending = {}
        for original in events:
            event = copy.deepcopy(original)
            validate(event)
            key = event["id"]
            old = pending.get(key, self.events.get(key, self.tombstones.get(key)))
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            combined = dict(self.events)
            combined.update(pending)
            assert_undo_graph(combined)
            self.events.update(pending)
            for event in pending.values():
                self._note(event)
            self._rebalance()

    def _rebalance(self):
        winners = winning_resets(self.events.values())
        for key, event in list(self.events.items()):
            if effects_discarded(event, winners):
                self.tombstones[key] = self.events.pop(key)
        for key, event in list(self.tombstones.items()):
            if not effects_discarded(event, winners):
                self.events[key] = self.tombstones.pop(key)

    def compact(self):
        self._rebalance()

    def history_size(self):
        return len(self.events)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
