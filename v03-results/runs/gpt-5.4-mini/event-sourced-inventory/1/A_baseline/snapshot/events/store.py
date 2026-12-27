import json
from copy import deepcopy
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _ensure_state(self, stream):
        return self.streams.setdefault(
            stream,
            {"stock": 0, "events": {}, "applied_upto": 0, "pending": 0},
        )

    def _replay(self, state):
        stock = state["stock"]
        seq = state["applied_upto"] + 1
        while True:
            event = state["events"].get(seq)
            if event is None:
                break
            stock = apply(stock, event)
            state["events"][seq] = event
            seq += 1
        state["stock"] = stock
        state["applied_upto"] = seq - 1
        state["pending"] = len(state["events"])

    def append(self, events):
        batch = []
        seen_in_batch = {}
        for event in events:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            key = (event.stream, event.seq)
            existing = seen_in_batch.get(key)
            if existing is not None:
                if existing != event:
                    raise ValueError("Conflicting duplicate event")
                continue
            seen_in_batch[key] = event
            batch.append(event)

        to_apply = {}
        for event in batch:
            state = self._ensure_state(event.stream)
            existing = state["events"].get(event.seq)
            if existing is not None and existing != event:
                raise ValueError("Conflicting duplicate event")
            to_apply.setdefault(event.stream, []).append(event)

        for stream, evs in to_apply.items():
            state = self._ensure_state(stream)
            for event in evs:
                state["events"][event.seq] = event
            self._replay(state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied_upto = state["applied_upto"]
        state["events"] = {seq: event for seq, event in state["events"].items() if seq > applied_upto}
        state["pending"] = len(state["events"])

    def export(self):
        return json.loads(json.dumps({"streams": self.streams}, default=lambda o: o.__dict__))

    @classmethod
    def restore(cls, data):
        store = cls()
        payload = deepcopy(data)
        store.streams = {}
        for stream, state in payload.get("streams", {}).items():
            events = {}
            for seq, event in state.get("events", {}).items():
                if isinstance(event, dict):
                    events[int(seq)] = Event(event["stream"], int(event["seq"]), event["kind"], int(event["amount"]))
                else:
                    events[int(seq)] = event
            store.streams[stream] = {
                "stock": state.get("stock", 0),
                "events": events,
                "applied_upto": state.get("applied_upto", 0),
                "pending": state.get("pending", len(events)),
            }
        return store
