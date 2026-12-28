import json

from .models import apply_kind


def _record(kind, amount, target=None):
    record = {"kind": kind, "amount": amount}
    if target is not None:
        record["target"] = target
    return record


def _identity(record):
    return (record["kind"], record["amount"], record.get("target"))


def _minimum_amount(kind):
    return 0 if kind == "reset" else 1


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            key = (event.stream, event.seq)
            payload = (event.kind, event.amount, event.target)
            previous = incoming.get(key)
            if previous is not None and previous != payload:
                raise ValueError("conflicting events in batch")
            incoming[key] = payload

        for (stream, seq), payload in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            seen = state["seen"].get(seq)
            if seen is not None and _identity(seen) != payload:
                raise ValueError("conflicting event")

        staged = {}
        for stream, _seq in incoming:
            if stream not in staged:
                staged[stream] = self._copy_state(self.streams.get(stream))

        for (stream, seq), (kind, amount, target) in incoming.items():
            state = staged[stream]
            if seq in state["seen"]:
                continue
            record = _record(kind, amount, target)
            state["seen"][seq] = record
            state["events"][seq] = dict(record)

        for state in staged.values():
            self._apply_prefix(state)

        self.streams.update(staged)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        state["events"] = {
            seq: payload
            for seq, payload in state["events"].items()
            if seq > version
        }

    def export(self):
        streams = {}
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): _export_payload(payload)
                    for seq, payload in state["events"].items()
                },
                "seen": {
                    str(seq): _export_payload(payload)
                    for seq, payload in state["seen"].items()
                },
            }
        return json.loads(json.dumps({"streams": streams}))

    @classmethod
    def restore(cls, data):
        store = cls()
        for stream, state in data["streams"].items():
            restored = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    int(seq): _import_payload(payload)
                    for seq, payload in state["events"].items()
                },
                "seen": {
                    int(seq): _import_payload(payload)
                    for seq, payload in state["seen"].items()
                },
            }
            store.streams[stream] = restored
        return store

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        state = self.streams.get(stream)
        version = 0 if state is None else state["version"]
        if seq > version:
            raise ValueError("sequence beyond applied version")
        if seq == 0 or state is None:
            return 0
        return _replay(state, seq)

    def _ensure(self, stream):
        state = self.streams.get(stream)
        if state is None:
            state = {"stock": 0, "version": 0, "events": {}, "seen": {}}
            self.streams[stream] = state
        return state

    def _copy_state(self, state):
        if state is None:
            return {"stock": 0, "version": 0, "events": {}, "seen": {}}
        return {
            "stock": state["stock"],
            "version": state["version"],
            "events": {seq: dict(payload) for seq, payload in state["events"].items()},
            "seen": {seq: dict(payload) for seq, payload in state["seen"].items()},
        }

    def _apply_prefix(self, state):
        seq = state["version"] + 1
        while seq in state["events"]:
            payload = state["events"][seq]
            if payload["kind"] == "correct":
                _validate_correction(state, payload)
            state["version"] = seq
            seq += 1
        state["stock"] = _replay(state, state["version"])


def _export_payload(payload):
    data = {"kind": payload["kind"], "amount": payload["amount"]}
    if payload.get("target") is not None:
        data["target"] = payload["target"]
    return data


def _import_payload(payload):
    return _record(payload["kind"], payload["amount"], payload.get("target"))


def _validate_correction(state, payload):
    target = payload["target"]
    original = state["seen"].get(target)
    if original is None or original["kind"] == "correct":
        raise ValueError("invalid correction target")
    if payload["amount"] < _minimum_amount(original["kind"]):
        raise ValueError("invalid correction amount")


def _replay(state, upto):
    corrections = {}
    for seq in range(1, upto + 1):
        payload = state["seen"][seq]
        if payload["kind"] == "correct":
            corrections[payload["target"]] = payload["amount"]
    stock = 0
    for seq in range(1, upto + 1):
        payload = state["seen"][seq]
        if payload["kind"] == "correct":
            continue
        amount = corrections.get(seq, payload["amount"])
        stock = apply_kind(stock, payload["kind"], amount)
    return stock
