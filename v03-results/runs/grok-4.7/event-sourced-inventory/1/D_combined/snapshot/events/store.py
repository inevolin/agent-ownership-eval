import copy

from .models import apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            signature = {"kind": event.kind, "amount": event.amount}
            by_seq = incoming.setdefault(event.stream, {})
            previous = by_seq.get(event.seq)
            if previous is None:
                by_seq[event.seq] = signature
            elif previous != signature:
                raise ValueError("Conflicting event")

        for stream, by_seq in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for seq, signature in by_seq.items():
                existing = _existing_signature(state, seq)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")

        for stream, by_seq in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                state = _empty_state()
                self.streams[stream] = state
            for seq, signature in by_seq.items():
                if _existing_signature(state, seq) is None:
                    state["events"][seq] = dict(signature)
            _replay(state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        applied = [seq for seq in state["events"] if seq <= version]
        for seq in applied:
            state["compacted"][seq] = state["events"].pop(seq)

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): dict(signature)
                    for seq, signature in state["events"].items()
                },
                "compacted": {
                    str(seq): dict(signature)
                    for seq, signature in state["compacted"].items()
                },
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        source = copy.deepcopy(data)
        store = cls()
        for name, state in source["streams"].items():
            store.streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    int(seq): {"kind": signature["kind"], "amount": signature["amount"]}
                    for seq, signature in state.get("events", {}).items()
                },
                "compacted": {
                    int(seq): {"kind": signature["kind"], "amount": signature["amount"]}
                    for seq, signature in state.get("compacted", {}).items()
                },
            }
        return store


def _empty_state():
    return {"stock": 0, "version": 0, "events": {}, "compacted": {}}


def _existing_signature(state, seq):
    if seq in state["events"]:
        return state["events"][seq]
    return state["compacted"].get(seq)


def _replay(state):
    while True:
        seq = state["version"] + 1
        signature = state["events"].get(seq)
        if signature is None:
            return
        state["stock"] = apply(state["stock"], _View(signature["kind"], signature["amount"]))
        state["version"] = seq


class _View:
    def __init__(self, kind, amount):
        self.kind = kind
        self.amount = amount
