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

    def _emit(self, kind, sku, amount, target=None, ref=None):
        counter, lamport = self.clock.next(self.store.known())
        event = {
            "id": f"{self.node}:{counter}", "node": self.node, "counter": counter,
            "lamport": lamport, "kind": kind, "sku": sku, "target": target,
            "amount": amount,
            "seen": sorted(item["id"] for item in self.store.events.values()) if kind == "reset" else [],
        }
        if ref is not None:
            event["ref"] = ref
        self.store.merge([event])
        return copy.deepcopy(event)

    def undo(self, event_id):
        current = self.store.events.get(event_id)
        if current is None:
            current = self.store.tombstones.get(event_id)
        if current is None:
            raise KeyError(event_id)
        if current["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        return self._emit("undo", "", 0, ref=event_id)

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

    def receive(self, events):
        accepted = self.store.merge(events)
        self.clock.observe(accepted)

    def export(self):
        return self.store.all()

    def sync(self, other):
        self.receive(other.export())

    def stock(self, sku):
        return stock(list(self.store.events.values()), sku)

    def compact(self):
        self.clock.observe(self.store.known())
        self.store.compact()

    def history_size(self):
        return len(self.store.events)
