import copy
import hashlib
import json

from .models import Event, apply_amount


def _signature(kind, amount, target):
    payload = json.dumps(
        {"kind": kind, "amount": amount, "target": target},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _payload(event):
    return {"kind": event.kind, "amount": event.amount, "target": event.target}


def _matches(stored, event):
    return (
        stored["kind"] == event.kind
        and stored["amount"] == event.amount
        and stored.get("target") == event.target
    )


def _blank_state():
    return {
        "stock": 0,
        "version": 0,
        "events": {},
        "compacted": {},
    }


def _applied_map(state):
    applied = {}
    for key, entry in state["compacted"].items():
        applied[int(key)] = entry
    version = state["version"]
    for key, entry in state["events"].items():
        seq = int(key)
        if seq <= version:
            applied[seq] = entry
    return applied


def _replay(state, upto):
    applied = _applied_map(state)
    winners = {}
    for seq in range(1, upto + 1):
        payload = applied[seq]
        if payload["kind"] != "correct":
            continue
        target = payload["target"]
        previous = winners.get(target)
        if previous is None or seq > previous[0]:
            winners[target] = (seq, payload["amount"])
    stock = 0
    for seq in range(1, upto + 1):
        payload = applied[seq]
        if payload["kind"] == "correct":
            continue
        amount = winners[seq][1] if seq in winners else payload["amount"]
        stock = apply_amount(stock, payload["kind"], amount)
    return stock


def _validate_correction(state, seq, payload):
    applied = _applied_map(state)
    target = payload["target"]
    target_payload = applied.get(target)
    if target_payload is None or target_payload["kind"] == "correct":
        raise ValueError("Invalid correction")
    minimum = 0 if target_payload["kind"] == "reset" else 1
    amount = payload["amount"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
        raise ValueError("Invalid correction")


def _apply_ready(state):
    seq = state["version"] + 1
    while True:
        key = str(seq)
        payload = state["events"].get(key)
        if payload is None:
            break
        if payload["kind"] == "correct":
            _validate_correction(state, seq, payload)
        state["version"] = seq
        seq += 1
    state["stock"] = _replay(state, state["version"]) if state["version"] else 0


def _known_payload(state, key):
    if key in state["events"]:
        return state["events"][key]
    compacted = state["compacted"].get(key)
    if compacted is None:
        return None
    if isinstance(compacted, str):
        return None
    return compacted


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
            if not _matches(_payload(previous), event):
                raise ValueError("Conflicting event")

        for stream, seq_map in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for seq, event in seq_map.items():
                key = str(seq)
                stored = _known_payload(state, key)
                if stored is not None:
                    if not _matches(stored, event):
                        raise ValueError("Conflicting event")
                    continue
                compacted = state["compacted"].get(key)
                if isinstance(compacted, str) and compacted != _signature(
                    event.kind, event.amount, event.target
                ):
                    raise ValueError("Conflicting event")

        updated = {}
        for stream, seq_map in incoming.items():
            state = copy.deepcopy(self.streams[stream]) if stream in self.streams else _blank_state()
            changed = False
            for seq, event in seq_map.items():
                key = str(seq)
                if key in state["events"] or key in state["compacted"]:
                    continue
                state["events"][key] = _payload(event)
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
                compacted[key] = {
                    "sig": _signature(payload["kind"], payload["amount"], payload.get("target")),
                    "kind": payload["kind"],
                    "amount": payload["amount"],
                    "target": payload.get("target"),
                }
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


