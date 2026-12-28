import copy

from .errors import ConflictError
from .ordering import order
from .state import winning_resets
from .validation import canonical, validate


class Store:
    def __init__(self):
        self.events = {}
        self.archived = {}
        self.max_lamport = 0
        self.max_counter = {}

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
                old = self.archived.get(key)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        combined = dict(self.events)
        combined.update(pending)
        _check_undo_graph(list(combined.values()) + list(self.archived.values()))
        self.events.update(pending)
        for event in pending.values():
            self._note(event)
        self._rebalance()

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

    def known(self, event_id):
        event = self.events.get(event_id)
        if event is None:
            event = self.archived.get(event_id)
        return None if event is None else copy.deepcopy(event)

    def observed_ids(self):
        return sorted(set(self.events) | set(self.archived))

    def next_clock(self, node):
        return 1 + self.max_counter.get(node, 0), 1 + self.max_lamport

    def history_size(self):
        return len(self.events)

    def compact(self):
        self._rebalance()

    def _rebalance(self):
        winners = winning_resets(self.events.values())
        for key, event in list(self.events.items()):
            if _fully_discarded(event, winners):
                self.archived[key] = event
                del self.events[key]
        for key, event in list(self.archived.items()):
            if not _fully_discarded(event, winners):
                self.events[key] = event
                del self.archived[key]

    def _note(self, event):
        lamport = event["lamport"]
        if lamport > self.max_lamport:
            self.max_lamport = lamport
        node = event["node"]
        counter = event["counter"]
        if counter > self.max_counter.get(node, 0):
            self.max_counter[node] = counter


def _fully_discarded(event, winners):
    kind = event["kind"]
    if kind not in ("add", "remove", "transfer"):
        return False
    skus = [event["sku"]]
    if kind == "transfer":
        skus.append(event["target"])
    for sku in skus:
        winner = winners.get(sku)
        if winner is None:
            return False
        observed = set(winner["seen"])
        observed.add(winner["id"])
        if event["id"] not in observed:
            return False
    return True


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
