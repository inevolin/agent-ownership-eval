import json

from .models import apply


class _Applied:
    def __init__(self, kind, amount):
        self.kind = kind
        self.amount = amount


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        staged = {}
        for event in events:
            signature = (event.kind, event.amount)
            planned = staged.setdefault(event.stream, {})
            if event.seq in planned:
                if planned[event.seq] != signature:
                    raise ValueError("Conflicting event")
                continue
            existing = self.streams.get(event.stream)
            if existing is not None and event.seq in existing["seen"]:
                if existing["seen"][event.seq] != signature:
                    raise ValueError("Conflicting event")
                continue
            planned[event.seq] = signature

        for stream, planned in staged.items():
            if not planned:
                continue
            state = self.streams.setdefault(stream, _empty_state())
            for seq, signature in planned.items():
                state["seen"][seq] = signature
                state["events"][seq] = signature
            _apply_contiguous(state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        state["events"] = {
            seq: payload
            for seq, payload in state["events"].items()
            if seq > version
        }

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): [kind, amount]
                    for seq, (kind, amount) in state["events"].items()
                },
                "seen": {
                    str(seq): [kind, amount]
                    for seq, (kind, amount) in state["seen"].items()
                },
            }
        return json.loads(json.dumps({"streams": streams}))

    @classmethod
    def restore(cls, data):
        raw = json.loads(json.dumps(data))
        store = cls()
        for name, state in raw["streams"].items():
            store.streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    int(seq): (kind, amount)
                    for seq, (kind, amount) in state["events"].items()
                },
                "seen": {
                    int(seq): (kind, amount)
                    for seq, (kind, amount) in state["seen"].items()
                },
            }
        return store


def _empty_state():
    return {"stock": 0, "version": 0, "events": {}, "seen": {}}


def _apply_contiguous(state):
    seq = state["version"] + 1
    while seq in state["events"]:
        kind, amount = state["events"][seq]
        state["stock"] = apply(state["stock"], _Applied(kind, amount))
        state["version"] = seq
        seq += 1
