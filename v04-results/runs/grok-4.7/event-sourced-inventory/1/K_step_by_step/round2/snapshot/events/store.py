import copy

from .models import Event, apply_amount


def _signature(event):
    if event.kind == "correct":
        return [event.kind, event.amount, event.target]
    return [event.kind, event.amount]


def _blank_state():
    return {
        "stock": 0,
        "applied": 0,
        "pending": {},
        "seen": {},
    }


def _parts(signature):
    kind = signature[0]
    amount = signature[1]
    target = signature[2] if len(signature) > 2 else None
    return kind, amount, target


def logical_stock(state, upto):
    versions = {}
    corrections = []
    for seq in range(1, upto + 1):
        kind, amount, target = _parts(state["seen"][str(seq)])
        if kind == "correct":
            corrections.append((target, amount))
        else:
            versions[seq] = [kind, amount]
    for target, amount in corrections:
        versions[target][1] = amount
    stock = 0
    for seq in range(1, upto + 1):
        if seq not in versions:
            continue
        kind, amount = versions[seq]
        stock = apply_amount(stock, kind, amount)
    return stock


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        incoming = {}
        for event in events:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            signature = _signature(event)
            by_seq = incoming.setdefault(event.stream, {})
            key = str(event.seq)
            previous = by_seq.get(key)
            if previous is not None and previous != signature:
                raise ValueError("Conflicting event")
            by_seq[key] = signature

        for stream, by_seq in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for key, signature in by_seq.items():
                existing = state["seen"].get(key)
                if existing is None:
                    existing = state["pending"].get(key)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")

        backup = copy.deepcopy(self.streams)
        try:
            for stream, by_seq in incoming.items():
                state = self.streams.setdefault(stream, _blank_state())
                for key, signature in by_seq.items():
                    if key in state["seen"] or key in state["pending"]:
                        continue
                    state["pending"][key] = signature
                self._advance(state)
        except Exception:
            self.streams = backup
            raise

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        # Signatures remain so duplicate detection and historical replay work
        # after applied payloads are reduced to the snapshot boundary.
        state["snapshot"] = state["applied"]
        state["stock"] = logical_stock(state, state["applied"]) if state["applied"] else 0

    def export(self):
        return {"streams": copy.deepcopy(self.streams)}

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or "streams" not in data:
            raise ValueError("Invalid export")
        store = cls()
        streams = copy.deepcopy(data["streams"])
        if not isinstance(streams, dict):
            raise ValueError("Invalid export")
        store.streams = streams
        return store

    def stock_at(self, stream, seq):
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        state = self.streams.get(stream)
        applied = 0 if state is None else state["applied"]
        if seq > applied:
            raise ValueError("Sequence beyond applied version")
        if seq == 0 or state is None:
            return 0
        return logical_stock(state, seq)

    def _advance(self, state):
        while True:
            next_seq = state["applied"] + 1
            key = str(next_seq)
            signature = state["pending"].get(key)
            if signature is None:
                return
            kind, amount, target = _parts(signature)
            if kind == "correct":
                self._validate_correction(state, amount, target)
            state["pending"].pop(key)
            state["seen"][key] = signature
            state["applied"] = next_seq
            state["stock"] = logical_stock(state, next_seq)

    def _validate_correction(self, state, amount, target):
        key = str(target)
        existing = state["seen"].get(key)
        if existing is None:
            raise ValueError("Invalid correction target")
        kind, _amount, _target = _parts(existing)
        if kind == "correct":
            raise ValueError("Invalid correction target")
        minimum = 0 if kind == "reset" else 1
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
            raise ValueError("Invalid amount")
