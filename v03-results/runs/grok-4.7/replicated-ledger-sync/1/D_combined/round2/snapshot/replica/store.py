import copy
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order
from .state import assert_undo_graph, is_reset_discarded

class Store:
    def __init__(self):
        self.events = {}
        self.tombstones = {}

    def known(self):
        return list(self.events.values()) + list(self.tombstones.values())

    def _existing(self, key):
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
                old = self._existing(key)
            if old is not None:
                if canonical(old) != canonical(event):
                    raise ConflictError("Conflicting event: " + key)
                continue
            pending[key] = event
        if pending:
            combined = dict(self.events)
            combined.update(pending)
            # Tombstoned events stay in the undo graph so a later undo of a
            # reset, or a cycle involving a retained undo, is still rejected.
            assert_undo_graph(list(combined.values()) + list(self.tombstones.values()))
            self.events.update(pending)
        self._restore_relevant()

    def _restore_relevant(self):
        restored = []
        for key, event in self.tombstones.items():
            if not self._redundant(event):
                restored.append(key)
        for key in restored:
            self.events[key] = self.tombstones.pop(key)

    def _redundant(self, event):
        kind = event["kind"]
        if kind in ("add", "remove"):
            skus = (event["sku"],)
        elif kind == "transfer":
            skus = (event["sku"], event["target"])
        else:
            return False
        # A delta is redundant only when every SKU it affects has discarded it.
        # Activity alone is not enough: an undo of that undo must be able to
        # restore the effect unless a reset has discarded it.
        return all(is_reset_discarded(self.events.values(), event["id"], sku) for sku in skus)

    def compact(self):
        redundant = [key for key, event in self.events.items() if self._redundant(event)]
        for key in redundant:
            self.tombstones[key] = self.events.pop(key)

    def history_size(self):
        return len(self.events)

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))
