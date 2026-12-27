import json
from copy import deepcopy
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _state_for(self, stream):
        return self.streams.setdefault(
            stream,
            {"stock": 0, "applied": 0, "events": {}, "seen": {}},
        )

    def _rebuild(self, state):
        stock = state["stock"]
        applied = state["applied"]
        if applied and state["events"]:
            for seq in range(1, applied + 1):
                event = state["events"].get(seq)
                if event is None:
                    continue
                stock = apply(stock, event)
        return stock

    def append(self, events):
        batch = list(events)
        normalized = []
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            normalized.append(event)

        by_stream = {}
        for event in normalized:
            by_stream.setdefault(event.stream, []).append(event)

        for stream, stream_events in by_stream.items():
            seen = {}
            state = self.streams.get(stream)
            for event in stream_events:
                key = event.seq
                existing = seen.get(key)
                if existing is not None and existing != event:
                    raise ValueError("Conflicting duplicate event")
                seen[key] = event
                if state is not None:
                    stored = state["seen"].get(key)
                    if stored is not None and stored != event:
                        raise ValueError("Conflicting duplicate event")
            state = self._state_for(stream)
            for event in stream_events:
                key = event.seq
                if key in state["seen"]:
                    continue
                state["seen"][key] = event
                state["events"][key] = event
            next_seq = state["applied"] + 1
            while next_seq in state["events"]:
                state["stock"] = apply(state["stock"], state["events"][next_seq])
                state["applied"] = next_seq
                next_seq += 1

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state["applied"]
        if applied <= 0:
            return
        state["events"] = {seq: event for seq, event in state["events"].items() if seq > applied}

    def export(self):
        return deepcopy({"streams": self.streams})

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = deepcopy(data["streams"])
        return store
