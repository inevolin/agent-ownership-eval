import hashlib
from copy import deepcopy

from .models import Event, apply


def _signature(kind, amount):
    # Stable digest so compacted events can be recognized without retaining payloads.
    return hashlib.sha256(f"{kind}:{amount}".encode("utf-8")).hexdigest()


def _blank_state():
    return {"stock": 0, "version": 0, "events": {}, "seen": {}}


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")

        staged = {}
        for event in batch:
            signature = _signature(event.kind, event.amount)
            proposed = staged.setdefault(event.stream, {})
            if event.seq in proposed:
                if proposed[event.seq] != signature:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None:
                existing = state["seen"].get(event.seq)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")
            proposed[event.seq] = signature

        changed = set()
        for event in batch:
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                continue
            if state is None:
                state = _blank_state()
                self.streams[event.stream] = state
            if event.seq in state["seen"]:
                continue
            state["seen"][event.seq] = _signature(event.kind, event.amount)
            state["events"][event.seq] = [event.kind, event.amount]
            changed.add(event.stream)

        for stream in changed:
            self._advance(stream)

    def _advance(self, stream):
        state = self.streams[stream]
        version = state["version"]
        events = state["events"]
        while version + 1 in events:
            version += 1
            kind, amount = events[version]
            state["stock"] = apply(state["stock"], Event(stream, version, kind, amount))
        state["version"] = version

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        applied = [seq for seq in state["events"] if seq <= version]
        for seq in applied:
            del state["events"][seq]

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): [kind, amount]
                    for seq, (kind, amount) in state["events"].items()
                },
                "seen": {str(seq): signature for seq, signature in state["seen"].items()},
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("streams"), dict):
            raise ValueError("Invalid export")
        source = deepcopy(data)
        store = cls()
        for name, state in source["streams"].items():
            events = {}
            for seq, payload in state.get("events", {}).items():
                kind, amount = payload
                events[int(seq)] = [kind, int(amount)]
            seen = {int(seq): signature for seq, signature in state.get("seen", {}).items()}
            store.streams[name] = {
                "stock": int(state["stock"]),
                "version": int(state["version"]),
                "events": events,
                "seen": seen,
            }
        return store
