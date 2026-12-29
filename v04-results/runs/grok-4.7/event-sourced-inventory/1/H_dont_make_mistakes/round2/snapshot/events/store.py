import hashlib
from copy import deepcopy

from .models import Event, apply_amount


def _signature(kind, amount, target=None):
    # Stable digest so compacted events can be recognized without retaining payloads.
    target_part = "" if target is None else str(target)
    return hashlib.sha256(f"{kind}:{amount}:{target_part}".encode("utf-8")).hexdigest()


def _event_signature(event):
    return _signature(event.kind, event.amount, event.target)


def _payload(kind, amount, target=None):
    return (kind, int(amount), None if target is None else int(target))


def _payload_from_event(event):
    return _payload(event.kind, event.amount, event.target)


def _blank_state():
    return {"stock": 0, "version": 0, "events": {}, "seen": {}, "history": {}}


def _known(state, extra=None):
    known = {}
    if state is not None:
        known.update(state["history"])
        known.update(state["events"])
    if extra:
        for seq, event in extra.items():
            known.setdefault(seq, _payload_from_event(event))
    return known


def _validate_correction(known, seq, payload):
    _kind, amount, target = payload
    if target not in known or target >= seq:
        raise ValueError("Invalid correction target")
    original_kind, _original_amount, _original_target = known[target]
    if original_kind == "correct":
        raise ValueError("Invalid correction target")
    minimum = 0 if original_kind == "reset" else 1
    if amount < minimum:
        raise ValueError("Invalid amount")


def _next_version(known, version):
    while version + 1 in known:
        version += 1
        payload = known[version]
        if payload[0] == "correct":
            _validate_correction(known, version, payload)
    return version


def replay(history, upto):
    corrections = {}
    for seq in range(1, upto + 1):
        kind, amount, target = history[seq]
        if kind != "correct":
            continue
        previous = corrections.get(target)
        if previous is None or seq > previous[0]:
            corrections[target] = (seq, amount)
    stock = 0
    for seq in range(1, upto + 1):
        kind, amount, _target = history[seq]
        if kind == "correct":
            continue
        if seq in corrections:
            amount = corrections[seq][1]
        stock = apply_amount(stock, kind, amount)
    return stock


def _export_payload(payload):
    kind, amount, target = payload
    return [kind, amount, target]


def _import_payload(payload):
    if not isinstance(payload, (list, tuple)) or len(payload) < 2:
        raise ValueError("Invalid export")
    kind, amount = payload[0], payload[1]
    target = payload[2] if len(payload) > 2 else None
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise ValueError("Invalid export")
    if target is not None and (isinstance(target, bool) or not isinstance(target, int)):
        raise ValueError("Invalid export")
    return _payload(kind, amount, target)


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
            signature = _event_signature(event)
            proposed = incoming.setdefault(event.stream, {})
            if event.seq in proposed:
                if _event_signature(proposed[event.seq]) != signature:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None:
                existing = state["seen"].get(event.seq)
                if existing is not None and existing != signature:
                    raise ValueError("Conflicting event")
            proposed[event.seq] = event

        # Validate corrections that would enter the applied prefix before mutating.
        for stream, proposed in incoming.items():
            state = self.streams.get(stream)
            known = _known(state, proposed)
            version = 0 if state is None else state["version"]
            _next_version(known, version)

        for stream, proposed in incoming.items():
            state = self.streams.get(stream)
            if state is None:
                state = _blank_state()
                self.streams[stream] = state
            for seq, event in proposed.items():
                if seq in state["seen"]:
                    continue
                state["seen"][seq] = _event_signature(event)
                state["events"][seq] = _payload_from_event(event)
            self._advance(stream)

    def _advance(self, stream):
        state = self.streams[stream]
        known = _known(state)
        version = _next_version(known, state["version"])
        for seq in range(state["version"] + 1, version + 1):
            state["history"][seq] = known[seq]
        state["version"] = version
        state["stock"] = replay(state["history"], version) if version else 0

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        # Snapshot of the applied prefix lives in history (needed for corrections
        # and historical queries). Drop applied payloads from the live log.
        applied = [seq for seq in state["events"] if seq <= version]
        for seq in applied:
            del state["events"][seq]

    def export(self):
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {
                    str(seq): _export_payload(payload)
                    for seq, payload in state["events"].items()
                },
                "seen": {str(seq): signature for seq, signature in state["seen"].items()},
                "history": {
                    str(seq): _export_payload(payload)
                    for seq, payload in state["history"].items()
                },
            }
        return deepcopy({"streams": streams})

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("streams"), dict):
            raise ValueError("Invalid export")
        source = deepcopy(data)
        store = cls()
        for name, state in source["streams"].items():
            if not isinstance(state, dict):
                raise ValueError("Invalid export")
            events = {}
            for seq, payload in state.get("events", {}).items():
                events[int(seq)] = _import_payload(payload)
            history = {}
            for seq, payload in state.get("history", {}).items():
                history[int(seq)] = _import_payload(payload)
            seen = {int(seq): signature for seq, signature in state.get("seen", {}).items()}
            store.streams[name] = {
                "stock": int(state["stock"]),
                "version": int(state["version"]),
                "events": events,
                "seen": seen,
                "history": history,
            }
        return store
