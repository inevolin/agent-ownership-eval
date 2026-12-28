import json
from .models import Event, apply

class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        for event in events:
            state = self.streams.setdefault(event.stream, {"stock":0,"version":0,"events":{},"seen":{}})
            state["stock"] = apply(state["stock"], event)
            state["version"] = max(state["version"], event.seq)

    def compact(self, stream):
        if stream in self.streams:
            self.streams[stream]["events"].clear()

    def export(self):
        return {"streams":self.streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = data["streams"]
        return store
