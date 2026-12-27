import copy

from .models import apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        staged = {}
        for event in batch:
            state = staged.setdefault(event.stream, {"events": {}, "applied": 0, "stock": 0, "snapshot": 0})
            existing = self.streams.get(event.stream)
            existing_record = self._get_record(existing, event.seq)
            staged_record = state["events"].get(event.seq)
            record = self._record(event)
            if staged_record is not None:
                if staged_record != record:
                    raise ValueError("Conflicting duplicate event")
                continue
            if existing_record is not None:
                if existing_record != record:
                    raise ValueError("Conflicting duplicate event")
                continue
            state["events"][event.seq] = record

        for stream, state in staged.items():
            current = copy.deepcopy(self.streams.get(stream, {"events": {}, "applied": 0, "stock": 0, "snapshot": 0}))
            current.setdefault("events", {})
            current.setdefault("applied", 0)
            current.setdefault("stock", 0)
            current.setdefault("snapshot", 0)
            current["events"].update(state["events"])
            self.streams[stream] = self._recompute(current)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state.get("applied", 0)
        if applied <= 0:
            return
        state["snapshot"] = state.get("stock", 0)
        state["events"] = {seq: record for seq, record in state["events"].items() if seq > applied}

    def export(self):
        return copy.deepcopy({"streams": self.streams})

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = copy.deepcopy(data["streams"])
        return store

    def _record(self, event):
        return (event.seq, event.kind, event.amount)

    def _get_record(self, state, seq):
        if state is None:
            return None
        return state.get("events", {}).get(seq)

    def _recompute(self, state):
        applied = state.get("applied", 0)
        stock = state.get("snapshot", 0)
        events = state.get("events", {})
        while (applied + 1) in events:
            applied += 1
            _, kind, amount = events[applied]
            if kind == "add":
                stock += amount
            elif kind == "remove":
                stock = max(0, stock - amount)
            else:
                stock = amount
        state["applied"] = applied
        state["stock"] = stock
        return state
