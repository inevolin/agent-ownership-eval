import copy
import hashlib
from .errors import ConflictError
from .validation import validate, canonical
from .ordering import order

def digest(event):
    if event.get("kind") == "compacted":
        return event["digest"]
    return hashlib.sha256(canonical(event).encode()).hexdigest()

class Store:
    def __init__(self):
        self.events = {}

    def merge(self, events):
        pending = copy.deepcopy(self.events)
        for original in events:
            event = copy.deepcopy(original)
            if not (isinstance(event, dict) and event.get("kind") == "compacted"):
                validate(event)
            key = event["id"]
            old = pending.get(key)
            if old is not None:
                if digest(old) != digest(event):
                    raise ConflictError("Conflicting event: " + key)
                if event["kind"] == "compacted":
                    pending[key] = event
                continue
            pending[key] = event
        from .validation import check_undo_graph
        check_undo_graph(pending)
        self.events = pending

    def all(self):
        return copy.deepcopy(sorted(self.events.values(), key=order))

    def compact(self):
        winners = {}
        for e in self.events.values():
            if e["kind"] == "reset":
                sku = e["sku"]
                if sku not in winners or (e["lamport"], e["node"]) > (winners[sku]["lamport"], winners[sku]["node"]):
                    winners[sku] = e
        for key, e in list(self.events.items()):
            if e["kind"] in ("add", "remove", "transfer"):
                skus = [e["sku"]] + ([e["target"]] if e["kind"] == "transfer" else [])
                if all(s in winners and key in winners[s]["seen"] for s in skus):
                    self.events[key] = {
                        "id": key, "node": e["node"], "counter": e["counter"],
                        "lamport": e["lamport"], "kind": "compacted", "digest": digest(e),
                    }
