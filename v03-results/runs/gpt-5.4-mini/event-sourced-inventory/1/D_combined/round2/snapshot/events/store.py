from .models import Event, apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def _state(self, stream):
        return self.streams.setdefault(
            stream,
            {"stock": 0, "version": 0, "events": {}, "history": {}, "corrections": {}},
        )

    def _logical_event(self, state, seq):
        event = state["history"].get(seq) or state["events"].get(seq)
        correction = state["corrections"].get(seq)
        if correction is not None:
            return correction
        return event

    def _recompute(self, state):
        stock = 0
        for seq in range(1, state["version"] + 1):
            event = self._logical_event(state, seq)
            if event is None:
                raise ValueError("Missing applied event")
            stock = apply(stock, event)
        state["stock"] = stock

    def _apply_pending(self, state):
        while (state["version"] + 1) in state["events"]:
            seq = state["version"] + 1
            event = state["events"].pop(seq)
            state["history"][seq] = event
            state["version"] = seq
            if event.kind == "correct":
                target = event.target
                if target >= seq or target not in state["history"]:
                    raise ValueError("Invalid correction target")
                if state["history"][target].kind == "correct":
                    raise ValueError("Cannot correct correction")
                state["corrections"][target] = event
                if event.seq > state["version"]:
                    pass
            self._recompute(state)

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
                "events": {seq: [e.stream, e.seq, e.kind, e.amount, e.target] for seq, e in state["events"].items()},
                "history": {seq: [e.stream, e.seq, e.kind, e.amount, e.target] for seq, e in state["history"].items()},
                "corrections": {seq: [e.stream, e.seq, e.kind, e.amount, e.target] for seq, e in state["corrections"].items()},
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
                "corrections": {int(seq): Event(*payload) for seq, payload in state.get("corrections", {}).items()},
            }
        return store
