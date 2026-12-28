import copy

from .models import apply


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            signature = _signature(event)
            by_seq = incoming.setdefault(event.stream, {})
            previous = by_seq.get(event.seq)
            if previous is None:
                by_seq[event.seq] = signature
            elif previous != signature:
                raise ValueError("Conflicting event")

        for stream, by_seq in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for seq, signature in by_seq.items():
                existing = _existing_signature(state, seq)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")

        simulated = {}
        for stream, by_seq in incoming.items():
            state = self.streams.get(stream)
            sim = _empty_state() if state is None else copy.deepcopy(state)
            for seq, signature in by_seq.items():
                if _existing_signature(sim, seq) is None:
                    sim["events"][seq] = dict(signature)
            _advance(sim)
            simulated[stream] = sim

        self.streams.update(simulated)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        applied = [seq for seq in state["events"] if seq <= version]
        for seq in applied:
            state["compacted"][seq] = state["events"].pop(seq)

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): dict(signature)
                    for seq, signature in state["events"].items()
                },
                "compacted": {
                    str(seq): dict(signature)
                    for seq, signature in state["compacted"].items()
                },
            }
        return copy.deepcopy({"streams": streams})

    @classmethod
    def restore(cls, data):
        source = copy.deepcopy(data)
        store = cls()
        for name, state in source["streams"].items():
            restored = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    int(seq): _normalize(signature)
                    for seq, signature in state.get("events", {}).items()
                },
                "compacted": {
                    int(seq): _normalize(signature)
                    for seq, signature in state.get("compacted", {}).items()
                },
            }
            restored["stock"] = stock_through(restored, restored["version"])
            store.streams[name] = restored
        return store


def _empty_state():
    return {"stock": 0, "version": 0, "events": {}, "compacted": {}}


def _signature(event):
    signature = {"kind": event.kind, "amount": event.amount}
    if event.kind == "correct":
        signature["target"] = event.target
    return signature


def _normalize(signature):
    normalized = {"kind": signature["kind"], "amount": signature["amount"]}
    if signature.get("kind") == "correct":
        normalized["target"] = signature["target"]
    return normalized


def _existing_signature(state, seq):
    if seq in state["events"]:
        return state["events"][seq]
    return state["compacted"].get(seq)


def _advance(state):
    new_version = state["version"]
    while _existing_signature(state, new_version + 1) is not None:
        new_version += 1
    if new_version == state["version"]:
        return
    for seq in range(state["version"] + 1, new_version + 1):
        signature = _existing_signature(state, seq)
        if signature["kind"] == "correct":
            _validate_correction(state, signature)
    state["stock"] = stock_through(state, new_version)
    state["version"] = new_version


def _validate_correction(state, signature):
    target = _existing_signature(state, signature["target"])
    if target is None or target["kind"] == "correct":
        raise ValueError("Invalid correction target")
    minimum = 0 if target["kind"] == "reset" else 1
    amount = signature["amount"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
        raise ValueError("Invalid amount")


def stock_through(state, version):
    winners = {}
    for seq in range(1, version + 1):
        signature = _existing_signature(state, seq)
        if signature is None:
            raise ValueError("Missing event")
        if signature["kind"] != "correct":
            continue
        _validate_correction(state, signature)
        target = signature["target"]
        previous = winners.get(target)
        if previous is None or seq > previous[0]:
            winners[target] = (seq, signature["amount"])
    stock = 0
    for seq in range(1, version + 1):
        signature = _existing_signature(state, seq)
        if signature["kind"] == "correct":
            continue
        amount = winners[seq][1] if seq in winners else signature["amount"]
        stock = apply(stock, _View(signature["kind"], amount))
    return stock


class _View:
    def __init__(self, kind, amount):
        self.kind = kind
        self.amount = amount
