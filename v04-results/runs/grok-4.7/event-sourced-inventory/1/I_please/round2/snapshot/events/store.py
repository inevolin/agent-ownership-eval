import json

from .models import apply_kind, minimum_amount


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        staged = {}
        for event in events:
            signature = (event.kind, event.amount, event.target)
            planned = staged.setdefault(event.stream, {})
            if event.seq in planned:
                if planned[event.seq] != signature:
                    raise ValueError("Conflicting event")
                continue
            existing = self.streams.get(event.stream)
            if existing is not None and event.seq in existing["seen"]:
                if existing["seen"][event.seq] != signature:
                    raise ValueError("Conflicting event")
                continue
            planned[event.seq] = signature

        tentative = {}
        for stream, planned in staged.items():
            if not planned:
                continue
            current = self.streams.get(stream)
            state = _copy_state(current) if current is not None else _empty_state()
            for seq, signature in planned.items():
                state["seen"][seq] = signature
                state["events"][seq] = signature
            _apply_contiguous(state)
            tentative[stream] = state

        for stream, state in tentative.items():
            self.streams[stream] = state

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
        state["snapshot"] = {
            "version": version,
            "stock": state["stock"],
            "history": dict(state["history"]),
        }

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): list(payload)
                    for seq, payload in state["events"].items()
                },
                "seen": {
                    str(seq): list(payload)
                    for seq, payload in state["seen"].items()
                },
                "history": {
                    str(seq): list(payload)
                    for seq, payload in state["history"].items()
                },
                "snapshot": _export_snapshot(state.get("snapshot")),
            }
        return json.loads(json.dumps({"streams": streams}))

    @classmethod
    def restore(cls, data):
        raw = json.loads(json.dumps(data))
        store = cls()
        for name, state in raw["streams"].items():
            restored = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    int(seq): _payload(payload)
                    for seq, payload in state["events"].items()
                },
                "seen": {
                    int(seq): _payload(payload)
                    for seq, payload in state["seen"].items()
                },
                "history": {
                    int(seq): _payload(payload)
                    for seq, payload in state.get("history", {}).items()
                },
                "snapshot": _import_snapshot(state.get("snapshot")),
            }
            restored["stock"] = replay_stock(restored["history"], restored["version"])
            store.streams[name] = restored
        return store


def replay_stock(history, upto):
    if upto <= 0:
        return 0
    winners = {}
    for seq in range(1, upto + 1):
        kind, amount, target = history[seq]
        if kind != "correct":
            continue
        previous = winners.get(target)
        if previous is None or seq > previous[0]:
            winners[target] = (seq, amount)
    stock = 0
    for seq in range(1, upto + 1):
        kind, amount, _target = history[seq]
        if kind == "correct":
            continue
        if seq in winners:
            amount = winners[seq][1]
        stock = apply_kind(stock, kind, amount)
    return stock


def _empty_state():
    return {
        "stock": 0,
        "version": 0,
        "events": {},
        "seen": {},
        "history": {},
        "snapshot": None,
    }


def _copy_state(state):
    snapshot = state.get("snapshot")
    return {
        "stock": state["stock"],
        "version": state["version"],
        "events": dict(state["events"]),
        "seen": dict(state["seen"]),
        "history": dict(state["history"]),
        "snapshot": None
        if snapshot is None
        else {
            "version": snapshot["version"],
            "stock": snapshot["stock"],
            "history": dict(snapshot["history"]),
        },
    }


def _apply_contiguous(state):
    seq = state["version"] + 1
    while seq in state["events"]:
        payload = state["events"][seq]
        state["history"][seq] = payload
        kind, amount, target = payload
        if kind == "correct":
            _validate_correction(state["history"], amount, target)
        state["version"] = seq
        seq += 1
    state["stock"] = replay_stock(state["history"], state["version"])


def _validate_correction(history, amount, target):
    if target not in history:
        raise ValueError("Invalid correction")
    kind, _amount, _target = history[target]
    if kind == "correct":
        raise ValueError("Invalid correction")
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum_amount(kind):
        raise ValueError("Invalid correction")


def _payload(payload):
    kind, amount, target = payload
    return (kind, amount, target)


def _export_snapshot(snapshot):
    if snapshot is None:
        return None
    return {
        "version": snapshot["version"],
        "stock": snapshot["stock"],
        "history": {
            str(seq): list(payload)
            for seq, payload in snapshot["history"].items()
        },
    }


def _import_snapshot(snapshot):
    if snapshot is None:
        return None
    return {
        "version": snapshot["version"],
        "stock": snapshot["stock"],
        "history": {
            int(seq): _payload(payload)
            for seq, payload in snapshot["history"].items()
        },
    }
