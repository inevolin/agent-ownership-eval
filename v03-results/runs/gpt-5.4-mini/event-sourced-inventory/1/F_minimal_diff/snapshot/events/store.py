import json
from .models import Event, apply

class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        pending = {}
        for event in batch:
            state = pending.setdefault(event.stream, self.streams.get(event.stream, {"stock": 0, "version": 0, "events": {}, "applied": {}}).copy())
            if event.seq in state["events"]:
                existing = state["events"][event.seq]
                if existing != event:
                    raise ValueError
                continue
            state["events"][event.seq] = event
        for stream, state in pending.items():
            current = self.streams.setdefault(stream, {"stock": 0, "version": 0, "events": {}, "applied": {}})
            for seq, event in state["events"].items():
                if seq in current["applied"]:
                    if current["applied"][seq] != event:
                        raise ValueError
                elif seq in current["events"]:
                    if current["events"][seq] != event:
                        raise ValueError
                else:
                    current["events"][seq] = event
            applied_any = True
            while applied_any:
                applied_any = False
                next_seq = current["version"] + 1
                if next_seq in current["events"]:
                    event = current["events"].pop(next_seq)
                    current["stock"] = apply(current["stock"], event)
                    current["version"] = next_seq
                    current["applied"][next_seq] = event
                    applied_any = True

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is not None:
            state["applied"].clear()

    def export(self):
        return {"streams": {stream: {"stock": state["stock"], "version": state["version"], "events": dict(state["events"]), "applied": dict(state["applied"])} for stream, state in self.streams.items()}}

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = {stream: {"stock": state["stock"], "version": state["version"], "events": dict(state["events"]), "applied": dict(state.get("applied", {}))} for stream, state in data["streams"].items()}
        return store
