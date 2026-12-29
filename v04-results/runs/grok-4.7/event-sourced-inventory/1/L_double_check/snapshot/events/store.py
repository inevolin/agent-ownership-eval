from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            per_stream = incoming.setdefault(event.stream, {})
            signature = (event.kind, event.amount)
            previous = per_stream.get(event.seq)
            if previous is None:
                per_stream[event.seq] = signature
            elif previous != signature:
                raise ValueError("Conflicting event")

        for stream, seqs in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for seq, signature in seqs.items():
                existing = _signature(state, seq)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")

        for stream, seqs in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                state = _new_state()
                self.streams[stream] = state
            for seq, signature in seqs.items():
                if _signature(state, seq) is None:
                    state["events"][seq] = signature
            _apply_prefix(stream, state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state["applied"]
        events = state["events"]
        compacted = state["compacted"]
        for seq in range(1, applied + 1):
            signature = events.pop(seq, None)
            if signature is not None:
                compacted[seq] = signature

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "applied": state["applied"],
                "events": {
                    str(seq): {"kind": kind, "amount": amount}
                    for seq, (kind, amount) in state["events"].items()
                },
                "compacted": {
                    str(seq): {"kind": kind, "amount": amount}
                    for seq, (kind, amount) in state["compacted"].items()
                },
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        for name, state in data["streams"].items():
            store.streams[name] = {
                "stock": state["stock"],
                "applied": state["applied"],
                "events": {
                    int(seq): (payload["kind"], payload["amount"])
                    for seq, payload in state["events"].items()
                },
                "compacted": {
                    int(seq): (payload["kind"], payload["amount"])
                    for seq, payload in state["compacted"].items()
                },
            }
        return store


def _new_state():
    return {"stock": 0, "applied": 0, "events": {}, "compacted": {}}


def _signature(state, seq):
    if seq in state["events"]:
        return state["events"][seq]
    return state["compacted"].get(seq)


def _apply_prefix(stream, state):
    seq = state["applied"] + 1
    events = state["events"]
    while seq in events:
        kind, amount = events[seq]
        state["stock"] = apply(state["stock"], Event(stream, seq, kind, amount))
        state["applied"] = seq
        seq += 1
