import json
from copy import deepcopy
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _ensure_state(self, stream):
        return self.streams.setdefault(
            stream,
            {"stock": 0, "events": {}, "applied_upto": 0, "pending": 0, "snapshots": {}},
        )

    def _event_sort_key(self, event):
        return event.seq

    def _is_correction(self, event):
        return event.kind == "correct"

    def _apply_sequence(self, events):
        stock = 0
        logical = {}
        for seq in sorted(events):
            event = events[seq]
            if event.kind == "correct":
                target = event.target
                if target is None or target >= seq or target < 1:
                    raise ValueError("Invalid correction target")
                target_event = logical.get(target)
                if target_event is None or target_event.kind == "correct":
                    raise ValueError("Invalid correction target")
                if target_event.kind == "reset":
                    if event.amount < 0:
                        raise ValueError("Invalid amount")
                else:
                    if event.amount < 1:
                        raise ValueError("Invalid amount")
                logical[target] = Event(target_event.stream, target_event.seq, target_event.kind, event.amount, target_event.target)
                continue
            logical[seq] = event
            stock = apply(stock, event)
        return stock, logical

    def _replay(self, state):
        stock = 0
        applied_upto = 0
        logical = {}
        seq = 1
        while True:
            event = state["events"].get(seq)
            if event is None:
                break
            if event.kind == "correct":
                target = event.target
                if target is None or target >= seq or target < 1:
                    raise ValueError("Invalid correction target")
                target_event = logical.get(target)
                if target_event is None or target_event.kind == "correct":
                    raise ValueError("Invalid correction target")
                logical[target] = Event(target_event.stream, target_event.seq, target_event.kind, event.amount, target_event.target)
                stock = 0
                for i in range(1, seq + 1):
                    ev = logical.get(i)
                    if ev is None:
                        continue
                    stock = apply(stock, ev)
            else:
                logical[seq] = event
                stock = apply(stock, event)
            applied_upto = seq
            seq += 1
        state["stock"] = stock
        state["applied_upto"] = applied_upto
        state["pending"] = len([s for s in state["events"] if s > applied_upto])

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

        by_stream = {}
        for event in batch:
            state = self._ensure_state(event.stream)
            existing = state["events"].get(event.seq)
            if existing is not None and existing != event:
                raise ValueError("Conflicting duplicate event")
            by_stream.setdefault(event.stream, []).append(event)

        for stream, evs in by_stream.items():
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
                    events[int(seq)] = Event(event["stream"], int(event["seq"]), event["kind"], int(event["amount"]), event.get("target"))
                else:
                    events[int(seq)] = event
            store.streams[stream] = {
                "stock": state.get("stock", 0),
                "events": events,
                "applied_upto": state.get("applied_upto", 0),
                "pending": state.get("pending", len(events)),
                "snapshots": state.get("snapshots", {}),
            }
        return store
