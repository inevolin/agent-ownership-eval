import copy

from .models import Event, apply


def _signature(event):
    return [event.kind, event.amount]


def _blank_state():
    return {
        "stock": 0,
        "applied": 0,
        "pending": {},
        "seen": {},
    }


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        incoming = {}
        for event in events:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            signature = _signature(event)
            by_seq = incoming.setdefault(event.stream, {})
            key = str(event.seq)
            previous = by_seq.get(key)
            if previous is not None and previous != signature:
                raise ValueError("Conflicting event")
            by_seq[key] = signature

        for stream, by_seq in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for key, signature in by_seq.items():
                existing = state["seen"].get(key)
                if existing is None:
                    existing = state["pending"].get(key)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")

        for stream, by_seq in incoming.items():
            state = self.streams.setdefault(stream, _blank_state())
            for key, signature in by_seq.items():
                if key in state["seen"] or key in state["pending"]:
                    continue
                state["pending"][key] = signature
            self._advance(state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        # Applied events are already reduced to signatures in "seen".
        # Drop any residual payload fields and record the snapshot boundary.
        state["snapshot"] = state["applied"]
        state["stock"] = state["stock"]

    def export(self):
        return {"streams": copy.deepcopy(self.streams)}

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or "streams" not in data:
            raise ValueError("Invalid export")
        store = cls()
        streams = copy.deepcopy(data["streams"])
        if not isinstance(streams, dict):
            raise ValueError("Invalid export")
        store.streams = streams
        return store

    def _advance(self, state):
        while True:
            key = str(state["applied"] + 1)
            signature = state["pending"].get(key)
            if signature is None:
                return
            state["pending"].pop(key)
            state["seen"][key] = signature
            kind, amount = signature
            state["stock"] = apply(state["stock"], Event("_", 1, kind, amount))
            state["applied"] += 1
