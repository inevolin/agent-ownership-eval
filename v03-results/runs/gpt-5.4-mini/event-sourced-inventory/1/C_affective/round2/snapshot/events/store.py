import json
from copy import deepcopy
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _state_for(self, stream):
        return self.streams.setdefault(
            stream,
            {"stock": 0, "applied": 0, "events": {}, "seen": {}, "corrections": {}, "history": {}},
        )

    def _base_event(self, state, seq):
        event = state["events"].get(seq)
        return event

    def _resolved_event(self, state, seq):
        event = state["events"].get(seq)
        if event is None:
            return None
        if event.kind == "correct":
            return None
        corrections = [c for c in state["corrections"].values() if c["target"] == seq and c["seq"] <= state["applied"]]
        if corrections:
            event = max(corrections, key=lambda c: c["seq"])["event"]
        return event

    def _rebuild(self, state, upto=None):
        limit = state["applied"] if upto is None else upto
        stock = 0
        for seq in range(1, limit + 1):
            event = self._resolved_event(state, seq)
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
                if event.kind == "correct":
                    state["corrections"][key] = {"event": event, "target": event.target}
                else:
                    state["events"][key] = event
            next_seq = state["applied"] + 1
            while next_seq in state["events"]:
                event = state["events"][next_seq]
                if event.kind == "correct":
                    target = event.target
                    if target is None or target >= next_seq or target not in state["events"]:
                        raise ValueError("Invalid correction target")
                    if state["events"][target].kind == "correct":
                        raise ValueError("Invalid correction target")
                    state["stock"] = self._rebuild(state, next_seq - 1)
                    state["applied"] = next_seq
                    next_seq += 1
                    continue
                state["stock"] = apply(state["stock"], event)
                state["applied"] = next_seq
                next_seq += 1
            state["stock"] = self._rebuild(state)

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
