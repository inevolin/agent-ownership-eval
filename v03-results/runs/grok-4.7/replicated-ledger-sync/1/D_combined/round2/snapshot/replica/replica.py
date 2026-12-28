import copy
from .store import Store
from .clock import Clock
from .state import stock
from .validation import quantity

class Replica(object):
    def __init__(self, node):
        self.node = node
        self.store = Store()
        self.clock = Clock(node)

    def _known(self):
        return self.store.known()

    def _emit(self, kind, sku, amount, target=None, ref=None):
        events = self._known()
        counter, lamport = self.clock.next(events)
        event = {
            "id": f"{self.node}:{counter}", "node": self.node, "counter": counter,
            "lamport": lamport, "kind": kind, "sku": sku, "target": target,
            "amount": amount,
            # Include tombstoned ids so a later reset still observes compacted
            # history. Otherwise a replica that never compacted would reapply
            # those deltas on top of this reset.
            "seen": sorted(e["id"] for e in events) if kind == "reset" else [],
        }
        if kind == "undo":
            event["ref"] = ref
        self.store.merge([event])
        return copy.deepcopy(self.store.events[event["id"]])

    def _lookup(self, event_id):
        event = self.store.events.get(event_id)
        if event is None:
            event = self.store.tombstones.get(event_id)
        if event is None:
            raise KeyError(event_id)
        return event

    def add(self, sku, amount):
        quantity(amount)
        return self._emit("add", sku, amount)

    def remove(self, sku, amount):
        quantity(amount)
        if self.stock(sku) < amount:
            raise ValueError("Insufficient stock")
        return self._emit("remove", sku, amount)

    def transfer(self, source, target, amount):
        quantity(amount)
        if source == target:
            raise ValueError("Same SKU")
        if self.stock(source) < amount:
            raise ValueError("Insufficient stock")
        return self._emit("transfer", source, amount, target)

    def reset(self, sku, amount):
        quantity(amount, zero=True)
        return self._emit("reset", sku, amount)

    def undo(self, event_id):
        event = self._lookup(event_id)
        if event["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        return self._emit("undo", "", 0, ref=event_id)

    def compact(self):
        self.store.compact()

    def history_size(self):
        return self.store.history_size()

    def receive(self, events):
        self.store.merge(events)

    def export(self):
        return self.store.all()

    def sync(self, other):
        self.receive(other.export())

    def stock(self, sku):
        return stock(list(self.store.events.values()), sku)
