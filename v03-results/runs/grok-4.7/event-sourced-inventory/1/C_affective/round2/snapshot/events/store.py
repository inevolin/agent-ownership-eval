import copy
import hashlib


def _fingerprint(kind, amount, target=None):
    if target is None:
        raw = f"{kind}\0{amount}".encode("utf-8")
    else:
        raw = f"{kind}\0{amount}\0{target}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _blank_state():
    return {
        "stock": 0,
        "applied": 0,
        "events": {},
        "fingerprints": {},
        "logical": {},
        "corrections": {},
    }


def _payload_from_event(event):
    return {"kind": event.kind, "amount": event.amount, "target": event.target}


def _same_payload(payload, event):
    return (
        payload["kind"] == event.kind
        and payload["amount"] == event.amount
        and payload.get("target") == event.target
    )


def _event_fingerprint(event):
    return _fingerprint(event.kind, event.amount, event.target)


def _payload_fingerprint(payload):
    return _fingerprint(payload["kind"], payload["amount"], payload.get("target"))


def _export_payload(payload):
    exported = {"kind": payload["kind"], "amount": payload["amount"]}
    if payload.get("target") is not None:
        exported["target"] = payload["target"]
    return exported


def _lookup_payload(state, seq, overlay):
    if seq in overlay:
        event = overlay[seq]
        return {"kind": event.kind, "amount": event.amount, "target": event.target}
    payload = state["events"].get(seq)
    if payload is not None:
        return payload
    if seq in state["logical"]:
        logical = state["logical"][seq]
        return {"kind": logical["kind"], "amount": logical["amount"], "target": None}
    if seq in state["corrections"]:
        corr = state["corrections"][seq]
        return {"kind": "correct", "amount": corr["amount"], "target": corr["target"]}
    return None


def _amount_valid_for_kind(kind, amount):
    if isinstance(amount, bool) or not isinstance(amount, int):
        return False
    if kind == "reset":
        return amount >= 0
    if kind in ("add", "remove"):
        return amount >= 1
    return False


def replay_stock(state, upto):
    winning = {}
    for cseq, corr in state["corrections"].items():
        if cseq > upto:
            continue
        previous = winning.get(corr["target"])
        if previous is None or cseq > previous[0]:
            winning[corr["target"]] = (cseq, corr["amount"])
    stock = 0
    for seq in range(1, upto + 1):
        logical = state["logical"].get(seq)
        if logical is None:
            continue
        amount = winning[seq][1] if seq in winning else logical["amount"]
        kind = logical["kind"]
        if kind == "add":
            stock += amount
        elif kind == "remove":
            stock = max(0, stock - amount)
        else:
            stock = amount
    return stock


class EventStore:
    def __init__(self):
        self.streams = {}

    def append(self, events):
        staged = {}
        for event in events:
            bucket = staged.setdefault(event.stream, {})
            previous = bucket.get(event.seq)
            if previous is not None and previous != event:
                raise ValueError("Conflicting event")
            state = self.streams.get(event.stream)
            if state is not None and self._conflicts(state, event):
                raise ValueError("Conflicting event")
            bucket[event.seq] = event

        for stream, batch in staged.items():
            state = self.streams.get(stream, _blank_state())
            self._validate_new_prefix(state, batch)

        for stream, batch in staged.items():
            created = stream not in self.streams
            state = self.streams.setdefault(stream, _blank_state())
            inserted = []
            try:
                for seq, event in batch.items():
                    if self._is_duplicate(state, event):
                        continue
                    state["events"][seq] = _payload_from_event(event)
                    inserted.append(seq)
                self._advance(state)
            except Exception:
                for seq in inserted:
                    state["events"].pop(seq, None)
                if created:
                    self.streams.pop(stream, None)
                raise

    def _conflicts(self, state, event):
        payload = state["events"].get(event.seq)
        if payload is not None:
            return not _same_payload(payload, event)
        fingerprint = state["fingerprints"].get(event.seq)
        if fingerprint is not None:
            return fingerprint != _event_fingerprint(event)
        if event.seq in state["logical"] or event.seq in state["corrections"]:
            existing = _lookup_payload(state, event.seq, {})
            return not _same_payload(existing, event)
        return False

    def _is_duplicate(self, state, event):
        payload = state["events"].get(event.seq)
        if payload is not None:
            return _same_payload(payload, event)
        fingerprint = state["fingerprints"].get(event.seq)
        if fingerprint is not None:
            return fingerprint == _event_fingerprint(event)
        if event.seq in state["logical"] or event.seq in state["corrections"]:
            existing = _lookup_payload(state, event.seq, {})
            return _same_payload(existing, event)
        return False

    def _validate_new_prefix(self, state, batch):
        applied = state["applied"]
        seen_corrections = dict(state["corrections"])
        while True:
            seq = applied + 1
            payload = _lookup_payload(state, seq, batch)
            if payload is None:
                return
            if payload["kind"] == "correct":
                self._validate_correction(state, batch, seen_corrections, seq, payload)
                seen_corrections[seq] = {"target": payload["target"], "amount": payload["amount"]}
            applied = seq

    def _validate_correction(self, state, batch, seen_corrections, seq, payload):
        target = payload["target"]
        if not isinstance(target, int) or isinstance(target, bool) or target < 1 or target >= seq:
            raise ValueError("Invalid correction target")
        target_payload = _lookup_payload(state, target, batch)
        if target_payload is None or target in seen_corrections or target_payload["kind"] == "correct":
            raise ValueError("Invalid correction target")
        if not _amount_valid_for_kind(target_payload["kind"], payload["amount"]):
            raise ValueError("Invalid correction amount")

    def _advance(self, state):
        logical = dict(state["logical"])
        corrections = dict(state["corrections"])
        applied = state["applied"]
        while True:
            seq = applied + 1
            payload = state["events"].get(seq)
            if payload is None:
                break
            if payload["kind"] == "correct":
                target = payload["target"]
                original = logical.get(target)
                if original is None or target in corrections:
                    raise ValueError("Invalid correction")
                if not _amount_valid_for_kind(original["kind"], payload["amount"]):
                    raise ValueError("Invalid correction")
                corrections[seq] = {"target": target, "amount": payload["amount"]}
            else:
                logical[seq] = {"kind": payload["kind"], "amount": payload["amount"]}
            applied = seq
        if applied == state["applied"]:
            return
        state["logical"] = logical
        state["corrections"] = corrections
        state["applied"] = applied
        state["stock"] = replay_stock(state, applied)

    def compact(self, stream):
        state = self.streams.get(stream)
        if state is None:
            return
        applied = state["applied"]
        for seq in [seq for seq in state["events"] if seq <= applied]:
            payload = state["events"].pop(seq)
            state["fingerprints"][seq] = _payload_fingerprint(payload)

    def export(self):
        streams = {}
        for stream, state in self.streams.items():
            streams[stream] = {
                "stock": state["stock"],
                "applied": state["applied"],
                "events": {
                    str(seq): _export_payload(payload)
                    for seq, payload in state["events"].items()
                },
                "fingerprints": {str(seq): fp for seq, fp in state["fingerprints"].items()},
                "logical": {
                    str(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                    for seq, payload in state["logical"].items()
                },
                "corrections": {
                    str(seq): {"target": payload["target"], "amount": payload["amount"]}
                    for seq, payload in state["corrections"].items()
                },
            }
        return copy.deepcopy({"streams": streams})

    @classmethod
    def restore(cls, data):
        data = copy.deepcopy(data)
        store = cls()
        for stream, state in data["streams"].items():
            restored = _blank_state()
            restored["stock"] = state["stock"]
            restored["applied"] = state["applied"]
            restored["events"] = {
                int(seq): {
                    "kind": payload["kind"],
                    "amount": payload["amount"],
                    "target": payload.get("target"),
                }
                for seq, payload in state.get("events", {}).items()
            }
            restored["fingerprints"] = {
                int(seq): fp for seq, fp in state.get("fingerprints", {}).items()
            }
            restored["logical"] = {
                int(seq): {"kind": payload["kind"], "amount": payload["amount"]}
                for seq, payload in state.get("logical", {}).items()
            }
            restored["corrections"] = {
                int(seq): {"target": payload["target"], "amount": payload["amount"]}
                for seq, payload in state.get("corrections", {}).items()
            }
            if not restored["logical"] and not restored["corrections"] and restored["applied"]:
                # Older exports only kept raw events. Rebuild logical history when present.
                for seq, payload in list(restored["events"].items()):
                    if seq <= restored["applied"] and payload["kind"] != "correct":
                        restored["logical"][seq] = {
                            "kind": payload["kind"],
                            "amount": payload["amount"],
                        }
                restored["stock"] = replay_stock(restored, restored["applied"])
            store.streams[stream] = restored
        return store
