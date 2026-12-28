import copy

from .models import Event


def _fingerprint(event):
    return (event.kind, event.amount, event.target)


def _empty_state():
    return {
        "stock": 0,
        "version": 0,
        "events": {},
        "seen": {},
        "history": {},
    }


def _payload_dict(kind, amount, target):
    return {"kind": kind, "amount": amount, "target": target}


def _from_payload(payload):
    return (payload["kind"], payload["amount"], payload.get("target"))


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        staged = {}
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")
            fingerprint = _fingerprint(event)
            stream_stage = staged.setdefault(event.stream, {})
            if event.seq in stream_stage:
                if stream_stage[event.seq] != fingerprint:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                if state["seen"][event.seq] != fingerprint:
                    raise ValueError("Conflicting event")
                continue
            stream_stage[event.seq] = fingerprint

        trial = {}
        for stream, items in staged.items():
            if not items:
                continue
            base = self.streams.get(stream)
            state = copy.deepcopy(base) if base is not None else _empty_state()
            for seq, fingerprint in items.items():
                state["seen"][seq] = fingerprint
                state["events"][seq] = fingerprint
            self._advance(state)
            trial[stream] = state

        for stream, state in trial.items():
            self.streams[stream] = state

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        for seq, payload in list(state["events"].items()):
            if seq <= state["version"]:
                state["history"].setdefault(seq, payload)
                del state["events"][seq]
        state["snapshot"] = {
            "version": state["version"],
            "stock": state["stock"],
        }

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): _payload_dict(kind, amount, target)
                    for seq, (kind, amount, target) in state["events"].items()
                },
                "seen": {
                    str(seq): _payload_dict(kind, amount, target)
                    for seq, (kind, amount, target) in state["seen"].items()
                },
                "history": {
                    str(seq): _payload_dict(kind, amount, target)
                    for seq, (kind, amount, target) in state.get("history", {}).items()
                },
                "snapshot": copy.deepcopy(state.get("snapshot")),
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        store = cls()
        incoming = copy.deepcopy(data)["streams"]
        for name, raw in incoming.items():
            state = _empty_state()
            state["stock"] = raw["stock"]
            state["version"] = raw["version"]
            state["events"] = {
                int(seq): _from_payload(payload)
                for seq, payload in raw.get("events", {}).items()
            }
            state["seen"] = {
                int(seq): _from_payload(payload)
                for seq, payload in raw.get("seen", {}).items()
            }
            state["history"] = {
                int(seq): _from_payload(payload)
                for seq, payload in raw.get("history", {}).items()
            }
            if "snapshot" in raw:
                state["snapshot"] = copy.deepcopy(raw.get("snapshot"))
            if not state["history"]:
                for seq, payload in state["events"].items():
                    if seq <= state["version"]:
                        state["history"][seq] = payload
            store.streams[name] = state
        return store

    def stock_through(self, stream, seq):
        state = self.streams.get(stream)
        version = 0 if state is None else state["version"]
        if seq > version:
            raise ValueError("Invalid sequence")
        if seq == 0 or state is None:
            return 0
        return _stock_through(state, seq)

    def _advance(self, state):
        advanced = False
        while True:
            nxt = state["version"] + 1
            payload = state["events"].get(nxt)
            if payload is None:
                break
            _validate_applied(state, payload)
            state["history"][nxt] = payload
            state["version"] = nxt
            advanced = True
        if advanced:
            state["stock"] = _stock_through(state, state["version"])


def _validate_applied(state, payload):
    kind, amount, target = payload
    if kind != "correct":
        return
    original = state["history"].get(target)
    if original is None:
        raise ValueError("Invalid correction target")
    original_kind = original[0]
    if original_kind == "correct":
        raise ValueError("Invalid correction target")
    minimum = 0 if original_kind == "reset" else 1
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
        raise ValueError("Invalid amount")


def _effective(state, seq, as_of):
    kind, amount, _target = state["history"][seq]
    if kind == "correct":
        return None
    best_seq = 0
    best_amount = amount
    for cseq, (ckind, camount, ctarget) in state["history"].items():
        if ckind == "correct" and ctarget == seq and best_seq < cseq <= as_of:
            best_seq = cseq
            best_amount = camount
    return kind, best_amount


def _stock_through(state, as_of):
    stock = 0
    for seq in range(1, as_of + 1):
        effective = _effective(state, seq, as_of)
        if effective is None:
            continue
        kind, amount = effective
        if kind == "add":
            stock += amount
        elif kind == "remove":
            stock = max(0, stock - amount)
        else:
            stock = amount
    return stock
