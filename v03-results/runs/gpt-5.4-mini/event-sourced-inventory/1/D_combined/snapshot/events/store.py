from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _state(self, stream):
        return self.streams.setdefault(
            stream,
            {"stock": 0, "version": 0, "events": {}, "history": {}},
        )

    def _apply_pending(self, state):
        while (state["version"] + 1) in state["events"]:
            seq = state["version"] + 1
            event = state["events"].pop(seq)
            state["stock"] = apply(state["stock"], event)
            state["version"] = seq
            state["history"][seq] = event

    def append(self, events):
        batch = []
        for event in events:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            batch.append(event)

        seen = {}
        for event in batch:
            key = (event.stream, event.seq)
            existing = seen.get(key)
            if existing is not None:
                if existing != event:
                    raise ValueError("Conflicting duplicate in batch")
                continue
            seen[key] = event

        # Validate before mutating any state.
        for event in seen.values():
            state = self._state(event.stream)
            stored = state["events"].get(event.seq)
            if stored is not None and stored != event:
                raise ValueError("Conflicting duplicate event")
            applied = state["history"].get(event.seq)
            if applied is not None and applied != event:
                raise ValueError("Conflicting old event")

        for event in seen.values():
            state = self._state(event.stream)
            if event.seq <= state["version"]:
                continue
            state["events"].setdefault(event.seq, event)
            self._apply_pending(state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        state["history"] = {seq: event for seq, event in state["history"].items()}

    def export(self):
        streams = {}
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {seq: [e.stream, e.seq, e.kind, e.amount] for seq, e in state["events"].items()},
                "history": {seq: [e.stream, e.seq, e.kind, e.amount] for seq, e in state["history"].items()},
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        for stream, state in data.get("streams", {}).items():
            store.streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {int(seq): Event(*payload) for seq, payload in state.get("events", {}).items()},
                "history": {int(seq): Event(*payload) for seq, payload in state.get("history", {}).items()},
            }
        return store
