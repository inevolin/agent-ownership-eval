import copy

from .models import Event, apply


def _fingerprint(event):
    return (event.kind, event.amount)


def _empty_state():
    return {
        "stock": 0,
        "version": 0,
        "events": {},
        "seen": {},
    }


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        staged = {}
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            fingerprint = _fingerprint(event)
            stream_stage = staged.setdefault(event.stream, {})
            if event.seq in stream_stage:
                if stream_stage[event.seq] != fingerprint:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                if state["seen"][event.seq] != fingerprint:
                    raise ValueError("Conflicting event")
                continue
            stream_stage[event.seq] = fingerprint

        for stream, items in staged.items():
            if not items:
                continue
            state = self.streams.setdefault(stream, _empty_state())
            for seq, fingerprint in items.items():
                state["seen"][seq] = fingerprint
                state["events"][seq] = fingerprint
            self._advance(stream, state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        for seq in list(state["events"]):
            if seq <= state["version"]:
                del state["events"][seq]

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): {"kind": kind, "amount": amount}
                    for seq, (kind, amount) in state["events"].items()
                },
                "seen": {
                    str(seq): {"kind": kind, "amount": amount}
                    for seq, (kind, amount) in state["seen"].items()
                },
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        incoming = copy.deepcopy(data)["streams"]
        for name, raw in incoming.items():
            state = _empty_state()
            state["stock"] = raw["stock"]
            state["version"] = raw["version"]
            state["events"] = {
                int(seq): (payload["kind"], payload["amount"])
                for seq, payload in raw.get("events", {}).items()
            }
            state["seen"] = {
                int(seq): (payload["kind"], payload["amount"])
                for seq, payload in raw.get("seen", {}).items()
            }
            store.streams[name] = state
        return store

    def _advance(self, stream, state):
        while True:
            nxt = state["version"] + 1
            payload = state["events"].get(nxt)
            if payload is None:
                return
            kind, amount = payload
            state["stock"] = apply(state["stock"], Event(stream, nxt, kind, amount))
            state["version"] = nxt
