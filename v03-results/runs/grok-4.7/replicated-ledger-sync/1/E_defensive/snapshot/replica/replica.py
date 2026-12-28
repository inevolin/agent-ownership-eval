"""A single replica of a replicated inventory."""

import copy

from .clock import Clock
from .state import stock
from .store import Store
from .validation import quantity


class Replica(object):
    """Independent inventory replica identified by a unique node name.

    Local mutations emit events. ``receive`` and ``sync`` merge remote
    histories so every replica that has seen the same events reports the
    same stock.
    """

    def __init__(self, node):
        if not isinstance(node, str) or not node:
            raise ValueError("Invalid node")
        self.node = node
        self.store = Store()
        self.clock = Clock(node)

    def _emit(self, kind, sku, amount, target=None, ref=None):
        events = self.store.all()
        counter, lamport = self.clock.next(events)
        event = {
            "id": f"{self.node}:{counter}",
            "node": self.node,
            "counter": counter,
            "lamport": lamport,
            "kind": kind,
            "sku": sku,
            "target": target,
            "amount": amount,
            # A reset discards effects of every event observed so far.
            # Undo events carry an empty observation set by definition.
            "seen": sorted(e["id"] for e in events) if kind == "reset" else [],
        }
        if kind == "undo":
            event["ref"] = ref
        self.store.merge([event])
        # Detach so callers cannot mutate the stored event.
        return copy.deepcopy(event)

    def add(self, sku, amount):
        """Add a positive quantity of ``sku`` and return the new event."""
        quantity(amount)
        if not isinstance(sku, str):
            raise ValueError("Invalid sku")
        return self._emit("add", sku, amount)

    def remove(self, sku, amount):
        """Remove a positive quantity if local stock is sufficient.

        Concurrent removals merged from other replicas may still drive
        stock negative; that negative value is preserved.
        """
        quantity(amount)
        if not isinstance(sku, str):
            raise ValueError("Invalid sku")
        if self.stock(sku) < amount:
            raise ValueError("Insufficient stock")
        return self._emit("remove", sku, amount)

    def transfer(self, source, target, amount):
        """Atomically move ``amount`` from ``source`` to ``target``.

        Requires sufficient local stock in ``source``. The same SKU for
        both sides is rejected. The resulting event affects the two SKUs
        independently when resets are applied.
        """
        quantity(amount)
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError("Invalid sku")
        if source == target:
            raise ValueError("Same SKU")
        if self.stock(source) < amount:
            raise ValueError("Insufficient stock")
        return self._emit("transfer", source, amount, target)

    def reset(self, sku, amount):
        """Set ``sku`` to a non-negative amount, discarding observed effects."""
        quantity(amount, zero=True)
        if not isinstance(sku, str):
            raise ValueError("Invalid sku")
        return self._emit("reset", sku, amount)

    def undo(self, event_id):
        """Emit an undo of a known event and return that undo event.

        Unknown ids raise ``KeyError``. Reset events cannot be undone.
        The undo is applied even if it makes local stock negative.
        Undoing an undo restores the earlier event when no other active
        undo still refers to it.
        """
        if not isinstance(event_id, str):
            raise KeyError(event_id)
        event = self.store.events.get(event_id)
        if event is None:
            raise KeyError(event_id)
        if event["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        return self._emit("undo", "", 0, ref=event_id)

    def receive(self, events):
        """Merge an iterable of events. The batch is all-or-nothing."""
        self.store.merge(events)

    def export(self):
        """Return every event sorted by ``(lamport, node, counter)``."""
        return self.store.all()

    def sync(self, other):
        """Copy every event known to ``other`` into this replica."""
        self.receive(other.export())

    def stock(self, sku):
        """Return the current stock of ``sku`` (initially zero)."""
        return stock(list(self.store.events.values()), sku)
