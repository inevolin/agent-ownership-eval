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
        counter, lamport = self.clock.next()
        event = {
            "id": f"{self.node}:{counter}", "node": self.node, "counter": counter,
            "lamport": lamport, "kind": kind, "sku": sku, "target": target,
            "amount": amount,
            "seen": sorted(self.store.known_ids()) if kind == "reset" else [],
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
        event = self.store.events.get(event_id)
        if event is None:
            raise KeyError(event_id)
        if event["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        counter, lamport = self.clock.next()
        undo_event = {
            "id": f"{self.node}:{counter}",
            "node": self.node,
            "counter": counter,
            "lamport": lamport,
            "kind": "undo",
            "sku": "",
            "target": None,
            "amount": 0,
            "seen": [],
            "ref": event_id,
        }
        self.store.merge([undo_event])
        return copy.deepcopy(undo_event)

    def receive(self, events):
        incoming = list(events)
        self.store.merge(incoming)
        self.clock.observe(incoming)

    def export(self):
        return self.store.all()

    def sync(self, other):
        self.receive(other.export())

    def stock(self, sku):
        return stock(list(self.store.events.values()), sku)

    def compact(self):
        removed = self.store.compact()
        self.clock.observe(removed)

    def history_size(self):
        return self.store.history_size()
