import hashlib
import json
from .models import Event, apply

def fingerprint(event):
    raw = json.dumps([event.stream, event.seq, event.kind, event.amount, event.target], separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()

def replay(state, through):
    logical = {}
    for seq in range(1, through + 1):
        kind, amount, target = state["history"][str(seq)]
        if kind == "correct":
            original = logical.get(target)
            if original is None:
                raise ValueError("Invalid correction target")
            if original[0] != "reset" and amount == 0:
                raise ValueError("Invalid correction amount")
            logical[target] = [original[0], amount]
        else:
            logical[seq] = [kind, amount]
    stock = 0
    for seq in range(1, through + 1):
        if seq in logical:
            kind, amount = logical[seq]
            stock = apply(stock, Event("replay", seq, kind, amount))
    return stock

class EventStore:
    def __init__(self):
        self.streams = {}

    def _empty(self):
        return {"stock":0,"version":0,"events":{},"seen":{},"history":{}}

    def append(self, events):
        batch = list(events)
        streams = json.loads(json.dumps(self.streams))
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Expected Event")
            state = streams.setdefault(event.stream, self._empty())
            seq = str(event.seq)
            fp = fingerprint(event)
            if seq in state["seen"]:
                if state["seen"][seq] != fp:
                    raise ValueError("Conflicting event")
                continue
            state["seen"][seq] = fp
            state["events"][seq] = [event.kind,event.amount,event.target]
        for stream in {event.stream for event in batch}:
            state = streams[stream]
            changed = False
            while str(state["version"] + 1) in state["events"]:
                seq = str(state["version"] + 1)
                state["history"][seq] = state["events"][seq]
                state["version"] += 1
                changed = True
            if changed:
                state["stock"] = replay(state, state["version"])
        self.streams = streams

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is not None:
            state["events"] = {seq:data for seq,data in state["events"].items()
                               if int(seq) > state["version"]}

    def export(self):
        return json.loads(json.dumps({"streams":self.streams}))

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = json.loads(json.dumps(data["streams"]))
        return store
