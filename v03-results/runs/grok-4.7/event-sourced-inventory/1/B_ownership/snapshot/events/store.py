import json
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            key = (event.stream, event.seq)
            payload = (event.kind, event.amount)
            previous = incoming.get(key)
            if previous is not None and previous != payload:
                raise ValueError("conflicting events in batch")
            incoming[key] = payload

        for (stream, seq), payload in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            seen = state["seen"].get(seq)
            if seen is not None and (seen["kind"], seen["amount"]) != payload:
                raise ValueError("conflicting event")

        touched = set()
        for (stream, seq), (kind, amount) in incoming.items():
            state = self.streams.get(stream)
            if state is not None and seq in state["seen"]:
                continue
            state = self._ensure(stream)
            record = {"kind": kind, "amount": amount}
            state["seen"][seq] = record
            state["events"][seq] = dict(record)
            touched.add(stream)

        for stream in touched:
            self._apply_prefix(self.streams[stream])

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
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                    for seq, payload in state["events"].items()
                },
                "seen": {
                    str(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                    for seq, payload in state["seen"].items()
                },
            }
        return json.loads(json.dumps({"streams": streams}))

    @classmethod
    def restore(cls, data):
        store = cls()
        for stream, state in data["streams"].items():
            store.streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    int(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                    for seq, payload in state["events"].items()
                },
                "seen": {
                    int(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                    for seq, payload in state["seen"].items()
                },
            }
        return store

    def _ensure(self, stream):
        state = self.streams.get(stream)
        if state is None:
            state = {"stock": 0, "version": 0, "events": {}, "seen": {}}
            self.streams[stream] = state
        return state

    def _apply_prefix(self, state):
        seq = state["version"] + 1
        stock = state["stock"]
        while seq in state["events"]:
            payload = state["events"][seq]
            stock = apply(stock, Event("_", seq, payload["kind"], payload["amount"]))
            state["version"] = seq
            seq += 1
        state["stock"] = stock
