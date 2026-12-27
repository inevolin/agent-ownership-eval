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

    def _emit(self, kind, sku, amount, target=None):
        events = self.store.all()
        counter, lamport = self.clock.next(events)
        event = {
            "id": f"{self.node}:{counter}", "node": self.node, "counter": counter,
            "lamport": lamport, "kind": kind, "sku": sku, "target": target,
            "amount": amount,
            "seen": sorted(e["id"] for e in events) if kind == "reset" else [],
        }
        self.store.merge([event])
        return copy.deepcopy(event)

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
        if event_id not in self.store.events:
            raise KeyError(event_id)
        target = self.store.events[event_id]
        if target["kind"] == "reset":
            raise ValueError("Reset events cannot be undone")
        events = self.store.all()
        counter, lamport = self.clock.next(events)
        event = {
            "id": f"{self.node}:{counter}", "node": self.node, "counter": counter,
            "lamport": lamport, "kind": "undo", "sku": "", "target": None,
            "amount": 0, "seen": [], "ref": event_id,
        }
        self.store.merge([event])
        return copy.deepcopy(event)

    def receive(self, events):
        self.store.merge(events)

    def export(self):
        return self.store.all()

    def sync(self, other):
        self.receive(other.export())

    def compact(self):
        self.store.compact()

    def history_size(self):
        return sum(e["kind"] != "compacted" for e in self.store.events.values())

    def stock(self, sku):
        return stock(list(self.store.events.values()), sku)
