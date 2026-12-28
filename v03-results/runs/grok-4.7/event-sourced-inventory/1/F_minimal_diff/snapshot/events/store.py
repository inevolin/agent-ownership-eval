import copy
import hashlib
import json

from .models import Event, apply


def _fingerprint(event):
    payload = json.dumps(
        [event.stream, event.seq, event.kind, event.amount],
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class EventStore:
    def __init__(self):
        self.streams = {}

    def _blank(self):
        return {"stock": 0, "applied": 0, "pending": {}, "compacted": {}}

    def append(self, events):
        planned = {}
        for event in events:
            bucket = planned.setdefault(event.stream, {})
            existing = bucket.get(event.seq)
            if existing is not None:
                if existing != event:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None and self._conflicts(state, event):
                raise ValueError("Conflicting event")
            bucket[event.seq] = event

        for stream, seqs in planned.items():
            state = self.streams.setdefault(stream, self._blank())
            for seq, event in seqs.items():
                key = str(seq)
                if key in state["pending"] or key in state["compacted"]:
                    continue
                state["pending"][key] = {
                    "kind": event.kind,
                    "amount": event.amount,
                    "fp": _fingerprint(event),
                }
            self._apply_contiguous(state, stream)

    def _conflicts(self, state, event):
        key = str(event.seq)
        if key in state["pending"]:
            return state["pending"][key]["fp"] != _fingerprint(event)
        if key in state["compacted"]:
            return state["compacted"][key] != _fingerprint(event)
        return False

    def _apply_contiguous(self, state, stream):
        applied = state["applied"]
        while True:
            key = str(applied + 1)
            record = state["pending"].get(key)
            if record is None:
                break
            event = Event(stream, applied + 1, record["kind"], record["amount"])
            state["stock"] = apply(state["stock"], event)
            applied += 1
        state["applied"] = applied

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state["applied"]
        pending = state["pending"]
        compacted = state["compacted"]
        for key in [key for key in pending if int(key) <= applied]:
            compacted[key] = pending[key]["fp"]
            del pending[key]

    def export(self):
        return copy.deepcopy({"streams": self.streams})

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = copy.deepcopy(data["streams"])
        return store
