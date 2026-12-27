import hashlib
import json
from .models import Event, apply

def fingerprint(event):
    raw = json.dumps([event.stream, event.seq, event.kind, event.amount], separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()

class EventStore:
    def __init__(self):
        self.streams = {}

    def _empty(self):
        return {"stock":0,"version":0,"events":{},"seen":{}}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Expected Event")
            key = (event.stream, event.seq)
            fp = fingerprint(event)
            state = self.streams.get(event.stream)
            old = incoming.get(key)
            if old is not None and fingerprint(old) != fp:
                raise ValueError("Conflicting event")
            if state is not None and str(event.seq) in state["seen"] and state["seen"][str(event.seq)] != fp:
                raise ValueError("Conflicting event")
            incoming[key] = event
        for event in incoming.values():
            state = self.streams.setdefault(event.stream, self._empty())
            seq = str(event.seq)
            if seq not in state["seen"]:
                state["seen"][seq] = fingerprint(event)
                state["events"][seq] = [event.kind, event.amount]
        for stream in {event.stream for event in batch}:
            state = self.streams[stream]
            while str(state["version"] + 1) in state["events"]:
                seq = state["version"] + 1
                kind, amount = state["events"][str(seq)]
                state["stock"] = apply(state["stock"], Event(stream, seq, kind, amount))
                state["version"] = seq

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is not None:
            state["events"] = {seq: data for seq, data in state["events"].items()
                               if int(seq) > state["version"]}

    def export(self):
        return json.loads(json.dumps({"streams":self.streams}))

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = json.loads(json.dumps(data["streams"]))
        return store
