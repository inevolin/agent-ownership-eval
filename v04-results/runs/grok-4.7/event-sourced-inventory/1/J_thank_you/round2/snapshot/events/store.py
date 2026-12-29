from .models import Event


def _blank_state():
    return {"stock": 0, "version": 0, "events": {}, "seen": {}, "history": {}}


def _payload(event):
    return [event.kind, event.amount, event.target]


def _apply_payload(stock, kind, amount):
    if kind == "add":
        return stock + amount
    if kind == "remove":
        return max(0, stock - amount)
    return amount


def logical_stock(history, upto):
    """Replay the logical prefix through upto, using corrections whose seq <= upto."""
    winning = {}
    for seq in range(1, upto + 1):
        kind, amount, target = history[seq]
        if kind != "correct":
            continue
        previous = winning.get(target)
        if previous is None or seq > previous[0]:
            winning[target] = (seq, amount)
    stock = 0
    for seq in range(1, upto + 1):
        kind, amount, _target = history[seq]
        if kind == "correct":
            continue
        if seq in winning:
            amount = winning[seq][1]
        stock = _apply_payload(stock, kind, amount)
    return stock


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        batch = list(events)
        for event in batch:
            if not isinstance(event, Event):
                raise ValueError("Invalid event")

        # Validate the whole batch before mutating so conflicts store nothing.
        planned = {}
        for event in batch:
            incoming = _payload(event)
            seq_map = planned.setdefault(event.stream, {})
            if event.seq in seq_map:
                if seq_map[event.seq] != incoming:
                    raise ValueError("Conflicting event")
                continue
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                if list(state["seen"][event.seq]) != incoming:
                    raise ValueError("Conflicting event")
                continue
            seq_map[event.seq] = incoming

        clones = {}
        for stream, seq_map in planned.items():
            if not seq_map:
                continue
            base = self.streams.get(stream)
            state = _clone_state(base) if base is not None else _blank_state()
            for seq, payload in seq_map.items():
                copied = list(payload)
                state["seen"][seq] = copied
                state["events"][seq] = list(copied)
            _apply_available(state)
            clones[stream] = state

        for stream, state in clones.items():
            self.streams[stream] = state

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        # Snapshot is stock + version + logical history. Drop applied payloads
        # from the live event map; keep fingerprints in seen and history for
        # duplicate detection, corrections, and historical queries.
        state["events"] = {
            seq: list(payload)
            for seq, payload in state["events"].items()
            if int(seq) > version
        }

    def export(self):
        exported = {"streams": {}}
        for name, state in self.streams.items():
            exported["streams"][name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": {str(seq): list(payload) for seq, payload in state["events"].items()},
                "seen": {str(seq): list(payload) for seq, payload in state["seen"].items()},
                "history": {str(seq): list(payload) for seq, payload in state["history"].items()},
            }
        return exported

    @classmethod
    def restore(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("streams"), dict):
            raise ValueError("Invalid export")
        store = cls()
        for name, state in data["streams"].items():
            if not isinstance(name, str) or not name:
                raise ValueError("Invalid stream")
            if not isinstance(state, dict):
                raise ValueError("Invalid export")
            version = _nonneg_int(state.get("version", 0))
            events = _copy_seq_map(state.get("events", {}))
            seen = _copy_seq_map(state.get("seen", {}))
            if "history" in state:
                history = _copy_seq_map(state.get("history", {}))
            else:
                history = {}
            for seq in range(1, version + 1):
                if seq not in history:
                    if seq in events:
                        history[seq] = list(events[seq])
                    elif seq in seen:
                        history[seq] = list(seen[seq])
                    else:
                        raise ValueError("Invalid export")
            restored = {
                "stock": 0,
                "version": version,
                "events": events,
                "seen": seen,
                "history": history,
            }
            _validate_applied_corrections(restored)
            restored["stock"] = logical_stock(history, version) if version else 0
            _apply_available(restored)
            store.streams[name] = restored
        return store


def _clone_state(state):
    return {
        "stock": state["stock"],
        "version": state["version"],
        "events": {seq: list(payload) for seq, payload in state["events"].items()},
        "seen": {seq: list(payload) for seq, payload in state["seen"].items()},
        "history": {seq: list(payload) for seq, payload in state["history"].items()},
    }


def _apply_available(state):
    events = state["events"]
    while state["version"] + 1 in events:
        seq = state["version"] + 1
        kind, amount, target = events[seq]
        if kind == "correct":
            _validate_correction(state["history"], seq, amount, target)
        state["history"][seq] = [kind, amount, target]
        state["version"] = seq
        state["stock"] = logical_stock(state["history"], seq)


def _validate_applied_corrections(state):
    history = state["history"]
    for seq in range(1, state["version"] + 1):
        kind, amount, target = history[seq]
        if kind == "correct":
            _validate_correction(history, seq, amount, target)


def _validate_correction(history, seq, amount, target):
    if target not in history or target >= seq:
        raise ValueError("Invalid correction target")
    kind, _amount, _target = history[target]
    if kind == "correct":
        raise ValueError("Invalid correction target")
    minimum = 0 if kind == "reset" else 1
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
        raise ValueError("Invalid amount")


def _nonneg_int(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("Invalid snapshot")
    return value


def _copy_seq_map(raw):
    copied = {}
    if not isinstance(raw, dict):
        raise ValueError("Invalid export")
    for seq, payload in raw.items():
        number = _positive_seq(seq)
        copied[number] = _normalize_payload(payload, number)
    return copied


def _normalize_payload(payload, seq):
    if not isinstance(payload, (list, tuple)) or len(payload) not in (2, 3):
        raise ValueError("Invalid event payload")
    kind = payload[0]
    amount = payload[1]
    target = payload[2] if len(payload) == 3 else None
    if kind not in ("add", "remove", "reset", "correct"):
        raise ValueError("Invalid event kind")
    if kind == "correct":
        if isinstance(target, bool) or not isinstance(target, int) or target < 1 or target >= seq:
            raise ValueError("Invalid correction target")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            raise ValueError("Invalid amount")
        return [kind, amount, target]
    if target is not None:
        raise ValueError("Invalid event payload")
    minimum = 0 if kind == "reset" else 1
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
        raise ValueError("Invalid amount")
    return [kind, amount, None]


def _positive_seq(seq):
    if isinstance(seq, bool):
        raise ValueError("Invalid sequence")
    if isinstance(seq, int):
        number = seq
    elif isinstance(seq, str) and seq.isdigit():
        number = int(seq)
    else:
        raise ValueError("Invalid sequence")
    if number < 1:
        raise ValueError("Invalid sequence")
    return number
