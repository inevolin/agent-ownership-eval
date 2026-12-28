import copy
import hashlib
import json

from .models import Event, replay_stock


def _fingerprint(event):
    payload = json.dumps(
        [event.stream, event.seq, event.kind, event.amount, event.target],
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _record(event):
    return {
        "kind": event.kind,
        "amount": event.amount,
        "target": event.target,
        "fp": _fingerprint(event),
    }


class EventStore:
    def __init__(self):
        self.streams = {}

    def _blank(self):
        return {"stock": 0, "applied": 0, "pending": {}, "history": [], "compacted": {}}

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

        prepared = {}
        for stream, seqs in planned.items():
            state = self.streams.get(stream, self._blank())
            prepared[stream] = self._integrate(state, seqs)

        for stream, state in prepared.items():
            self.streams[stream] = state

    def _conflicts(self, state, event):
        key = str(event.seq)
        fp = _fingerprint(event)
        if key in state["pending"]:
            return state["pending"][key]["fp"] != fp
        if event.seq <= state["applied"]:
            return state["history"][event.seq - 1]["fp"] != fp
        if key in state["compacted"]:
            return state["compacted"][key] != fp
        return False

    def _integrate(self, state, seqs):
        pending = copy.deepcopy(state["pending"])
        history = copy.deepcopy(state["history"])
        compacted = copy.deepcopy(state["compacted"])
        for seq, event in seqs.items():
            key = str(seq)
            if key in pending or seq <= len(history) or key in compacted:
                continue
            pending[key] = _record(event)
        applied = len(history)
        while True:
            key = str(applied + 1)
            record = pending.get(key)
            if record is None:
                break
            if record["kind"] == "correct":
                self._validate_correction(history, record)
            history.append(record)
            del pending[key]
            applied += 1
        return {
            "stock": replay_stock(history, applied),
            "applied": applied,
            "pending": pending,
            "history": history,
            "compacted": compacted,
        }

    def _validate_correction(self, history, record):
        target = record["target"]
        if target > len(history):
            raise ValueError("Invalid correction target")
        target_event = history[target - 1]
        if target_event["kind"] == "correct":
            raise ValueError("Cannot correct a correction")
        minimum = 0 if target_event["kind"] == "reset" else 1
        if record["amount"] < minimum:
            raise ValueError("Invalid amount")

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        compacted = state["compacted"]
        for index, record in enumerate(state["history"]):
            compacted[str(index + 1)] = record["fp"]
        pending = state["pending"]
        for key in [key for key in pending if int(key) <= state["applied"]]:
            compacted[key] = pending[key]["fp"]
            del pending[key]

    def export(self):
        return copy.deepcopy({"streams": self.streams})

    @classmethod
    def restore(cls, data):
        store = cls()
        store.streams = copy.deepcopy(data["streams"])
        return store
