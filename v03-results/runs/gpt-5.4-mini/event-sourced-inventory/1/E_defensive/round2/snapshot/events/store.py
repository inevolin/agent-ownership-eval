import json
from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        if not batch:
            return

        per_key = {}
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            key = (event.stream, event.seq)
            existing = per_key.get(key)
            if existing is None:
                per_key[key] = event
            elif existing != event:
                raise ValueError("Conflicting duplicate in batch")

        for event in per_key.values():
            state = self.streams.get(event.stream)
            if state is None:
                continue
            stored = state["by_seq"].get(event.seq)
            if stored is not None and stored != event:
                raise ValueError("Conflicting duplicate event")

        for event in batch:
            state = self.streams.setdefault(event.stream, self._new_state())
            stored = state["by_seq"].get(event.seq)
            if stored is not None:
                continue
            state["by_seq"][event.seq] = event
            self._recompute_stream(state)
            self._validate_applied_prefix(state)

    def _new_state(self):
        return {
            "by_seq": {},
            "version": 0,
            "stock": 0,
            "snapshot_seq": 0,
            "snapshot_stock": 0,
            "history": {},
        }

    def _logical_event(self, state, seq):
        event = state["by_seq"][seq]
        if event.kind != "correct":
            return event
        target = event.target
        while True:
            target_event = state["by_seq"].get(target)
            if target_event is None:
                return None
            if target_event.kind != "correct":
                return Event(target_event.stream, target_event.seq, target_event.kind, event.amount)
            target = target_event.target

    def _recompute_stream(self, state):
        snapshot_seq = state.get("snapshot_seq", 0)
        stock = state.get("snapshot_stock", 0)
        version = snapshot_seq
        history = {}
        for seq in sorted(state["by_seq"]):
            if seq <= snapshot_seq:
                continue
            if seq != version + 1:
                break
            logical = self._logical_event(state, seq)
            if logical is None:
                break
            history[seq] = stock
            stock = apply(stock, logical)
            version = seq
        state["stock"] = stock
        state["version"] = version
        state["history"] = history

    def _validate_applied_prefix(self, state):
        version = state["version"]
        for seq in range(1, version + 1):
            event = state["by_seq"].get(seq)
            if event is None:
                raise ValueError("Gap in applied prefix")
            if event.kind == "correct":
                target = event.target
                if target >= seq:
                    raise ValueError("Invalid correction target")
                target_event = state["by_seq"].get(target)
                if target_event is None or target_event.kind == "correct":
                    raise ValueError("Invalid correction target")
                if event.amount < 0:
                    raise ValueError("Invalid correction amount")

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        state["snapshot_seq"] = state["version"]
        state["snapshot_stock"] = state["stock"]
        state["by_seq"] = {seq: event for seq, event in state["by_seq"].items() if seq > state["version"]}
        self._recompute_stream(state)

    def export(self):
        streams = {}
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "snapshot_seq": state.get("snapshot_seq", 0),
                "snapshot_stock": state.get("snapshot_stock", 0),
                "by_seq": [
                    {"stream": e.stream, "seq": e.seq, "kind": e.kind, "amount": e.amount, "target": e.target}
                    for e in state["by_seq"].values()
                ],
                "history": state.get("history", {}),
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        raw_streams = data.get("streams", {}) if isinstance(data, dict) else {}
        for stream, state in raw_streams.items():
            restored = store._new_state()
            restored["stock"] = state.get("stock", 0)
            restored["version"] = state.get("version", 0)
            restored["snapshot_seq"] = state.get("snapshot_seq", 0)
            restored["snapshot_stock"] = state.get("snapshot_stock", 0)
            for item in state.get("by_seq", []):
                event = Event(item["stream"], item["seq"], item["kind"], item["amount"], item.get("target"))
                restored["by_seq"][event.seq] = event
            store.streams[stream] = restored
            store._recompute_stream(restored)
        return store
