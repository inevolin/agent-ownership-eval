import copy
import hashlib

from .models import apply


def _fingerprint(kind, amount):
    raw = f"{kind}\0{amount}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _blank_state():
    return {
        "stock": 0,
        "applied": 0,
        "events": {},
        "fingerprints": {},
    }


def _same_payload(payload, event):
    return payload["kind"] == event.kind and payload["amount"] == event.amount


class _Payload:
    def __init__(self, kind, amount):
        self.kind = kind
        self.amount = amount


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        staged = {}
        for event in events:
            bucket = staged.setdefault(event.stream, {})
            previous = bucket.get(event.seq)
            if previous is not None and previous != event:
                raise ValueError("Conflicting event")
            state = self.streams.get(event.stream)
            if state is not None and self._conflicts(state, event):
                raise ValueError("Conflicting event")
            bucket[event.seq] = event

        for stream, batch in staged.items():
            state = self.streams.setdefault(stream, _blank_state())
            for seq, event in batch.items():
                if self._is_duplicate(state, event):
                    continue
                state["events"][seq] = {"kind": event.kind, "amount": event.amount}
            self._advance(state)

    def _conflicts(self, state, event):
        payload = state["events"].get(event.seq)
        if payload is not None:
            return not _same_payload(payload, event)
        fingerprint = state["fingerprints"].get(event.seq)
        if fingerprint is not None:
            return fingerprint != _fingerprint(event.kind, event.amount)
        return False

    def _is_duplicate(self, state, event):
        payload = state["events"].get(event.seq)
        if payload is not None:
            return _same_payload(payload, event)
        fingerprint = state["fingerprints"].get(event.seq)
        if fingerprint is not None:
            return fingerprint == _fingerprint(event.kind, event.amount)
        return False

    def _advance(self, state):
        while True:
            seq = state["applied"] + 1
            payload = state["events"].get(seq)
            if payload is None:
                return
            state["stock"] = apply(state["stock"], _Payload(payload["kind"], payload["amount"]))
            state["applied"] = seq

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state["applied"]
        for seq in [seq for seq in state["events"] if seq <= applied]:
            payload = state["events"].pop(seq)
            state["fingerprints"][seq] = _fingerprint(payload["kind"], payload["amount"])

    def export(self):
        streams = {}
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "applied": state["applied"],
                "events": {
                    str(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                    for seq, payload in state["events"].items()
                },
                "fingerprints": {str(seq): fp for seq, fp in state["fingerprints"].items()},
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        data = copy.deepcopy(data)
        store = cls()
        for stream, state in data["streams"].items():
            restored = _blank_state()
            restored["stock"] = state["stock"]
            restored["applied"] = state["applied"]
            restored["events"] = {
                int(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                for seq, payload in state.get("events", {}).items()
            }
            restored["fingerprints"] = {
                int(seq): fp for seq, fp in state.get("fingerprints", {}).items()
            }
            store.streams[stream] = restored
        return store
