import copy
import hashlib
import json

from .models import Event, apply


def _signature(kind, amount):
    payload = f"{kind}:{amount}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _blank_state():
    return {
        "stock": 0,
        "version": 0,
        "events": {},
        "compacted": {},
    }


def _apply_ready(state):
    seq = state["version"] + 1
    while True:
        key = str(seq)
        payload = state["events"].get(key)
        if payload is None:
            break
        event = Event("_", seq, payload["kind"], payload["amount"])
        state["stock"] = apply(state["stock"], event)
        state["version"] = seq
        seq += 1


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")

        incoming = {}
        for event in batch:
            seq_map = incoming.setdefault(event.stream, {})
            previous = seq_map.get(event.seq)
            if previous is None:
                seq_map[event.seq] = event
                continue
            if (previous.kind, previous.amount) != (event.kind, event.amount):
                raise ValueError("Conflicting event")

        for stream, seq_map in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for seq, event in seq_map.items():
                key = str(seq)
                if key in state["compacted"]:
                    if state["compacted"][key] != _signature(event.kind, event.amount):
                        raise ValueError("Conflicting event")
                elif key in state["events"]:
                    stored = state["events"][key]
                    if stored["kind"] != event.kind or stored["amount"] != event.amount:
                        raise ValueError("Conflicting event")

        updated = {}
        for stream, seq_map in incoming.items():
            state = copy.deepcopy(self.streams[stream]) if stream in self.streams else _blank_state()
            changed = False
            for seq, event in seq_map.items():
                key = str(seq)
                if key in state["compacted"] or key in state["events"]:
                    continue
                state["events"][key] = {"kind": event.kind, "amount": event.amount}
                changed = True
            if not changed:
                continue
            _apply_ready(state)
            updated[stream] = state

        self.streams.update(updated)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        compacted = dict(state["compacted"])
        events = dict(state["events"])
        for key, payload in list(events.items()):
            if int(key) <= state["version"]:
                compacted[key] = _signature(payload["kind"], payload["amount"])
                del events[key]
        state["compacted"] = compacted
        state["events"] = events

    def export(self):
        return json.loads(json.dumps({"streams": self.streams}))

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or "streams" not in data:
            raise ValueError("Invalid snapshot")
        store = cls()
        store.streams = copy.deepcopy(data["streams"])
        return store
