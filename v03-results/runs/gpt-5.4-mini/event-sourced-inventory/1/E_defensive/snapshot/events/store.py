import json
from .models import Event, apply


class EventStore:
    def __init__(self):
        # Per-stream state keeps applied stock, compacted snapshot information,
        # and an exact index of stored events for duplicate/conflict detection.
        self.streams = {}

    def append(self, events):
        batch = list(events)
        if not batch:
            return

        # Validate batch consistency first so the append is atomic.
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

        # Check against stored history before mutating any state.
        for event in per_key.values():
            state = self.streams.get(event.stream)
            if state is None:
                continue
            stored = state["events"].get(event.seq)
            if stored is not None and stored != event:
                raise ValueError("Conflicting duplicate event")

        # Apply the batch atomically. We update stored event metadata even for
        # out-of-order events so duplicates and conflicts can be recognized
        # after compaction and restoration.
        for event in batch:
            state = self.streams.setdefault(
                event.stream,
                {"stock": 0, "version": 0, "events": {}, "seen": {}, "snapshot_seq": 0},
            )
            stored = state["events"].get(event.seq)
            if stored is not None:
                # Exact duplicate is ignored.
                continue
            state["events"][event.seq] = event
            state["seen"][event.seq] = event
            self._recompute_stream(state)

    def _recompute_stream(self, state):
        snapshot_seq = state.get("snapshot_seq", 0)
        stock = state.get("snapshot_stock", 0)
        version = snapshot_seq
        for seq in sorted(state["events"]):
            if seq <= snapshot_seq:
                continue
            if seq == version + 1:
                stock = apply(stock, state["events"][seq])
                version = seq
            elif seq > version + 1:
                break
        state["stock"] = stock
        state["version"] = version

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        # Snapshot the applied prefix and drop payloads for applied events only.
        snapshot_seq = state["version"]
        state["snapshot_seq"] = snapshot_seq
        state["snapshot_stock"] = state["stock"]
        state["events"] = {seq: event for seq, event in state["events"].items() if seq > snapshot_seq}

    def export(self):
        streams = {}
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "snapshot_seq": state.get("snapshot_seq", 0),
                "snapshot_stock": state.get("snapshot_stock", 0),
                "events": [
                    {"stream": e.stream, "seq": e.seq, "kind": e.kind, "amount": e.amount}
                    for e in state["events"].values()
                ],
                "seen": [
                    {"stream": e.stream, "seq": e.seq, "kind": e.kind, "amount": e.amount}
                    for e in state["seen"].values()
                ],
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        raw_streams = data.get("streams", {}) if isinstance(data, dict) else {}
        for stream, state in raw_streams.items():
            restored = {
                "stock": state.get("stock", 0),
                "version": state.get("version", 0),
                "snapshot_seq": state.get("snapshot_seq", 0),
                "snapshot_stock": state.get("snapshot_stock", 0),
                "events": {},
                "seen": {},
            }
            for item in state.get("events", []):
                event = Event(item["stream"], item["seq"], item["kind"], item["amount"])
                restored["events"][event.seq] = event
            for item in state.get("seen", []):
                event = Event(item["stream"], item["seq"], item["kind"], item["amount"])
                restored["seen"][event.seq] = event
            store.streams[stream] = restored
        return store
