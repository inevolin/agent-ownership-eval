"""A single replica of a replicated inventory."""

import copy

from .clock import Clock
from .state import active_flags, stock
from .store import Store
from .validation import quantity


def _reset_key(event):
    return (event["lamport"], event["node"], event["counter"])


def _affected_skus(event):
    kind = event["kind"]
    if kind in ("add", "remove"):
        return (event["sku"],)
    if kind == "transfer":
        return (event["sku"], event["target"])
    return ()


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
        # Floors cover events discarded by compact(), which must not be
        # reused as local ids or as a Lamport baseline.
        counter, lamport = self.clock.next(
            self.store.events.values(),
            floor_counter=self.store.max_counter.get(self.node, 0),
            floor_lamport=self.store.max_lamport,
        )
        event = {
            "id": f"{self.node}:{counter}",
            "node": self.node,
            "counter": counter,
            "lamport": lamport,
            "kind": kind,
            "sku": sku,
            "target": target,
            "amount": amount,
            # A reset discards effects of every event observed so far,
            # including ones later dropped by compact(). Undo events carry
            # an empty observation set by definition.
            "seen": sorted(self.store.observed_ids()) if kind == "reset" else [],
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
            event = self.store.tombstones.get(event_id)
        if event is None:
            raise KeyError(event_id)
        if event["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        return self._emit("undo", "", 0, ref=event_id)

    def receive(self, events):
        """Merge an iterable of events. The batch is all-or-nothing."""
        self.store.merge(events)
        # A concurrent reset may not have observed events we compacted.
        # If those events are delivered again they are identical duplicates
        # and stay tombstoned; if the new winner no longer discards them,
        # put them back so projection matches an uncompacted replica.
        self._resurrect()

    def export(self):
        """Return every event sorted by ``(lamport, node, counter)``."""
        return self.store.all()

    def sync(self, other):
        """Copy every event known to ``other`` into this replica."""
        self.receive(other.export())

    def stock(self, sku):
        """Return the current stock of ``sku`` (initially zero)."""
        return stock(list(self.store.events.values()), sku)

    def history_size(self):
        """Return how many original events are still retained."""
        return len(self.store.events)

    def compact(self):
        """Drop delta events whose effects every affected SKU has discarded.

        Reset events are kept. A transfer is dropped only when both of its
        SKUs have a winning reset that observed it. Compacted ids remain
        known so a conflicting reuse still raises ``ConflictError``, and a
        later local reset still observes them. Stock and future merges with
        uncompacted replicas stay convergent.
        """
        redundant = [
            event["id"]
            for event in self.store.events.values()
            if self._is_redundant(event)
        ]
        self.store.bury(redundant)

    def _winners(self):
        events = list(self.store.events.values())
        flags = active_flags(events)
        winners = {}
        for event in events:
            if event["kind"] != "reset" or not flags.get(event["id"], False):
                continue
            current = winners.get(event["sku"])
            if current is None or _reset_key(event) > _reset_key(current):
                winners[event["sku"]] = event
        return winners

    def _is_redundant(self, event, winners=None):
        skus = _affected_skus(event)
        if not skus:
            return False
        if winners is None:
            winners = self._winners()
        for sku in skus:
            winner = winners.get(sku)
            if winner is None or event["id"] not in winner["seen"]:
                return False
        return True

    def _resurrect(self):
        if not self.store.tombstones:
            return
        winners = self._winners()
        restore = [
            event["id"]
            for event in self.store.tombstones.values()
            if not self._is_redundant(event, winners)
        ]
        self.store.restore(restore)
