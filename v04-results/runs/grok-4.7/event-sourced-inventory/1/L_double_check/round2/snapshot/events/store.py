from .models import apply_values


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        incoming = {}
        for event in batch:
            per_stream = incoming.setdefault(event.stream, {})
            signature = (event.kind, event.amount, event.target)
            previous = per_stream.get(event.seq)
            if previous is None:
                per_stream[event.seq] = signature
            elif previous != signature:
                raise ValueError("Conflicting event")

        for stream, seqs in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                continue
            for seq, signature in seqs.items():
                existing = _signature(state, seq)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")

        for stream, seqs in incoming.items():
            _validate_new_prefix(self.streams.get(stream), seqs)

        for stream, seqs in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                state = _new_state()
                self.streams[stream] = state
            for seq, signature in seqs.items():
                if _signature(state, seq) is None:
                    state["events"][seq] = signature
            _recompute(state)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state["applied"]
        events = state["events"]
        compacted = state["compacted"]
        for seq in range(1, applied + 1):
            signature = events.pop(seq, None)
            if signature is not None:
                compacted[seq] = signature

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "applied": state["applied"],
                "events": {
                    str(seq): _sig_to_payload(signature)
                    for seq, signature in state["events"].items()
                },
                "compacted": {
                    str(seq): _sig_to_payload(signature)
                    for seq, signature in state["compacted"].items()
                },
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        for name, raw in data["streams"].items():
            state = _new_state()
            state["events"] = {
                int(seq): _payload_to_sig(payload)
                for seq, payload in raw["events"].items()
            }
            state["compacted"] = {
                int(seq): _payload_to_sig(payload)
                for seq, payload in raw["compacted"].items()
            }
            _recompute(state)
            store.streams[name] = state
        return store


def stock_through(state, upto):
    overrides = {}
    for seq in range(1, upto + 1):
        kind, amount, target = _signature(state, seq)
        if kind == "correct":
            previous = overrides.get(target)
            if previous is None or previous[0] < seq:
                overrides[target] = (seq, amount)
    stock = 0
    for seq in range(1, upto + 1):
        kind, amount, target = _signature(state, seq)
        if kind == "correct":
            continue
        if seq in overrides:
            amount = overrides[seq][1]
        stock = apply_values(stock, kind, amount)
    return stock


def _new_state():
    return {"stock": 0, "applied": 0, "events": {}, "compacted": {}}


def _signature(state, seq):
    if seq in state["events"]:
        return state["events"][seq]
    return state["compacted"].get(seq)


def _merged(state, incoming, seq):
    if seq in incoming:
        return incoming[seq]
    if state is None:
        return None
    return _signature(state, seq)


def _validate_new_prefix(state, incoming):
    applied = 0 if state is None else state["applied"]
    seq = applied + 1
    while True:
        signature = _merged(state, incoming, seq)
        if signature is None:
            break
        kind, amount, target = signature
        if kind == "correct":
            target_sig = _merged(state, incoming, target)
            if target_sig is None or target_sig[0] == "correct":
                raise ValueError("Invalid correction target")
            minimum = 0 if target_sig[0] == "reset" else 1
            if amount < minimum:
                raise ValueError("Invalid amount")
        seq += 1


def _recompute(state):
    seq = 1
    while _signature(state, seq) is not None:
        seq += 1
    applied = seq - 1
    state["applied"] = applied
    state["stock"] = 0 if applied == 0 else stock_through(state, applied)


def _sig_to_payload(signature):
    kind, amount, target = signature
    return {"kind": kind, "amount": amount, "target": target}


def _payload_to_sig(payload):
    return (payload["kind"], payload["amount"], payload.get("target"))
