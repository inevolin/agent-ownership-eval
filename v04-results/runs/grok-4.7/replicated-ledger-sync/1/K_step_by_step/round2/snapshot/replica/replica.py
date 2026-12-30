import copy
from .store import Store
from .clock import Clock
from .state import stock, validate_undo_graph, compaction_ids
from .validation import quantity

class Replica(object):
    def __init__(self, node):
        self.node = node
        self.store = Store()
        self.store.before_commit = self._check_graph
        self.clock = Clock(node)

    def _check_graph(self, existing, pending):
        validate_undo_graph(list(existing.values()) + list(pending.values()))

    def _emit(self, kind, sku, amount, target=None, ref=None):
        counter, lamport = self.clock.next(self.store)
        event = {
            "id": f"{self.node}:{counter}", "node": self.node, "counter": counter,
            "lamport": lamport, "kind": kind, "sku": sku, "target": target,
            "amount": amount,
            "seen": self.store.known_ids() if kind == "reset" else [],
        }
        if kind == "undo":
            event["ref"] = ref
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
        return self._emit("undo", "", 0, ref=event_id)

    def receive(self, events):
        self.store.merge(events)

    def export(self):
        return self.store.all()

    def sync(self, other):
        self.receive(other.export())

    def stock(self, sku):
        return stock(list(self.store.events.values()), sku)

    def history_size(self):
        return len(self.store.events)

    def compact(self):
        self.store.drop(compaction_ids(list(self.store.events.values())))
