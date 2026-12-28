"""Event store with out-of-order append, compaction, and snapshot export.

Assumptions:
- Sequence numbers are unique per stream and must be applied in numeric order.
- Only the contiguous prefix starting at seq 1 affects stock. Later events wait.
- Exact duplicates (same stream, seq, kind, amount, and correction target) are
  idempotent no-ops.
- A conflicting (stream, seq) pair rejects the entire batch with no mutation.
- A correction replaces the amount of an earlier event once it joins the
  applied prefix. Invalid targets reject that append batch atomically.
- Stock is always recomputed by replaying logical history so clamped removals
  stay correct after a correction. The highest correction sequence wins.
- Compaction keeps the applied logical history (needed for replay and later
  corrections) plus digests so old events can still be recognized, and drops
  applied payloads from the pending event map.
- Export data is fully detached from the store and safe to JSON-encode.
"""

import copy
import hashlib

from .models import Event, replay_stock


def _digest(kind, amount, target=None):
    """Return a stable identity token that does not preserve the raw payload.

    Non-correction events keep the historical kind/amount token so compacted
    duplicates still match. Corrections also bind the target sequence.
    SHA-256 collisions are treated as the same event.
    """
    if kind == "correct":
        raw = f"correct\0{amount}\0{target}".encode("utf-8")
    else:
        raw = f"{kind}\0{amount}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _blank_state():
    """Create an empty stream record.

    stock/version together are the applied snapshot (version 0 means nothing
    applied yet). events holds payloads still needed until compact. history
    keeps every applied logical event so stock can be replayed after
    compaction. seen maps every stored sequence to a digest, including
    compacted ones.
    """
    return {"stock": 0, "version": 0, "events": {}, "seen": {}, "history": {}}


def _as_int(value, label):
    """Reject booleans and non-integers, which are invalid numeric inputs."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Invalid {label}")
    return value


def _parse_seq(key):
    """Parse an export sequence key.

    JSON object keys are strings. Internal keys may already be ints. Leading
    zeros are rejected so "01" cannot alias sequence 1. Booleans are invalid.
    """
    if isinstance(key, bool) or (not isinstance(key, int) and not isinstance(key, str)):
        raise ValueError("Invalid export")
    if isinstance(key, int):
        seq = key
    else:
        if not key.isdigit():
            raise ValueError("Invalid export")
        if len(key) > 1 and key.startswith("0"):
            raise ValueError("Invalid export")
        seq = int(key)
    if seq < 1:
        raise ValueError("Invalid export")
    return seq


def _copy_payload(payload):
    """Detach a logical payload from caller or store dicts."""
    copied = {"kind": payload["kind"], "amount": payload["amount"]}
    if payload["kind"] == "correct":
        copied["target"] = payload["target"]
    return copied


def _payload_from_event(event):
    payload = {"kind": event.kind, "amount": event.amount}
    if event.kind == "correct":
        payload["target"] = event.target
    return payload


def _validate_correction(history, payload):
    """Reject a correction that does not name a correctable applied event.

    The target must already be in the applied prefix, must not itself be a
    correction, and the replacement amount must be legal for that kind.
    """
    target = payload.get("target")
    original = history.get(target)
    if original is None or original["kind"] == "correct":
        raise ValueError("Invalid correction target")
    minimum = 0 if original["kind"] == "reset" else 1
    amount = payload.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < minimum:
        raise ValueError("Invalid amount")


class EventStore:
    """Append-only per-stream log with gap-aware application and compaction."""

    def __init__(self):
        # stream name -> state dict. Mutated only after a batch is fully valid.
        self.streams = {}

    def append(self, events):
        """Atomically store events and apply any newly contiguous prefix.

        Exact duplicates already stored, or repeated inside the batch, are
        ignored. Conflicting duplicates raise ValueError and store nothing
        from this batch. Non-event inputs raise ValueError. Corrections are
        validated only when they become part of the contiguous applied prefix;
        an invalid target rejects the entire batch with no mutation.
        """
        batch = self._materialize(events)
        planned = {}
        for event in batch:
            self._validate_event(event)
            incoming = planned.setdefault(event.stream, {})
            if event.seq in incoming:
                previous = incoming[event.seq]
                if (
                    previous.kind != event.kind
                    or previous.amount != event.amount
                    or previous.target != event.target
                ):
                    raise ValueError("Conflicting duplicate in batch")
                # Identical repeat inside the batch: keep a single copy.
                continue
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                if state["seen"][event.seq] != _digest(event.kind, event.amount, event.target):
                    raise ValueError("Conflicting event")
                # Exact duplicate of a stored or compacted event: ignore.
                continue
            incoming[event.seq] = event

        # Simulate on detached copies so an invalid correction cannot commit
        # any stream touched by this batch.
        staged = {}
        for stream, seqmap in planned.items():
            if not seqmap:
                continue
            base = self.streams.get(stream)
            state = copy.deepcopy(base) if base is not None else _blank_state()
            for seq, event in seqmap.items():
                state["seen"][seq] = _digest(event.kind, event.amount, event.target)
                # Payloads stay until compact so a later gap fill can replay them.
                state["events"][seq] = _payload_from_event(event)
            self._apply_ready(state)
            staged[stream] = state

        for stream, state in staged.items():
            self.streams[stream] = state

    def compact(self, stream):
        """Snapshot the applied prefix and drop applied event payloads.

        Logical history and digests are retained so historical queries,
        corrections, and duplicate or conflict checks still work. Pending
        events past the gap are left untouched. Unknown streams are a no-op.
        Invalid stream names raise ValueError.
        """
        if not isinstance(stream, str) or not stream:
            raise ValueError("Invalid stream")
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        history = state.setdefault("history", {})
        # Keep a detached logical copy before discarding the pending-map payload.
        for seq in list(state["events"]):
            if seq <= version:
                if seq not in history:
                    history[seq] = _copy_payload(state["events"][seq])
                del state["events"][seq]

    def export(self):
        """Return a JSON-serializable deep copy of the store.

        Sequence keys are strings because JSON object keys cannot be integers.
        history preserves applied corrections so stock_at survives compaction.
        The returned structure shares no mutable objects with the store.
        """
        streams = {}
        for name, state in self.streams.items():
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": _export_payloads(state["events"]),
                "seen": {str(seq): digest for seq, digest in state["seen"].items()},
                "history": _export_payloads(state.get("history", {})),
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        """Rebuild a store from export data without aliasing caller objects.

        Applied stock and version are checked against logical history when that
        history is present. Payloads with seq greater than version remain
        pending. seen digests restore duplicate and conflict detection,
        including compacted events. A missing history is rebuilt from applied
        payloads when those payloads are still present.
        """
        if not isinstance(data, dict) or "streams" not in data:
            raise ValueError("Invalid export")
        # Detach immediately so later caller mutations cannot affect us.
        data = copy.deepcopy(data)
        streams_in = data["streams"]
        if not isinstance(streams_in, dict):
            raise ValueError("Invalid export")
        store = cls()
        for name, raw in streams_in.items():
            if not isinstance(name, str) or not name or not isinstance(raw, dict):
                raise ValueError("Invalid export")
            stock = _as_int(raw.get("stock", 0), "stock")
            version = _as_int(raw.get("version", 0), "version")
            if stock < 0 or version < 0:
                raise ValueError("Invalid export")
            events_in = raw.get("events", {})
            seen_in = raw.get("seen", {})
            if not isinstance(events_in, dict) or not isinstance(seen_in, dict):
                raise ValueError("Invalid export")
            history_provided = "history" in raw
            history_in = raw.get("history", {})
            if not isinstance(history_in, dict):
                raise ValueError("Invalid export")
            state = _blank_state()
            state["stock"] = stock
            state["version"] = version
            for key, digest in seen_in.items():
                seq = _parse_seq(key)
                if not isinstance(digest, str) or not digest:
                    raise ValueError("Invalid export")
                state["seen"][seq] = digest
            for key, payload in events_in.items():
                seq = _parse_seq(key)
                parsed = _parse_payload(seq, payload)
                digest = _digest(parsed["kind"], parsed["amount"], parsed.get("target"))
                existing = state["seen"].get(seq)
                if existing is not None and existing != digest:
                    raise ValueError("Invalid export")
                state["seen"][seq] = digest
                state["events"][seq] = parsed
            if history_provided:
                for key, payload in history_in.items():
                    seq = _parse_seq(key)
                    if seq > version:
                        raise ValueError("Invalid export")
                    parsed = _parse_payload(seq, payload)
                    event_payload = state["events"].get(seq)
                    if event_payload is not None and event_payload != parsed:
                        raise ValueError("Invalid export")
                    digest = _digest(parsed["kind"], parsed["amount"], parsed.get("target"))
                    existing = state["seen"].get(seq)
                    if existing is not None and existing != digest:
                        raise ValueError("Invalid export")
                    state["seen"][seq] = digest
                    state["history"][seq] = parsed
            else:
                for seq, payload in list(state["events"].items()):
                    if seq <= version:
                        state["history"][seq] = _copy_payload(payload)
            for seq in range(1, version + 1):
                if seq not in state["seen"]:
                    raise ValueError("Invalid export")
            history_complete = all(seq in state["history"] for seq in range(1, version + 1))
            if history_provided or history_complete:
                if not history_complete:
                    raise ValueError("Invalid export")
                for seq in range(1, version + 1):
                    payload = state["history"][seq]
                    if payload["kind"] == "correct":
                        _validate_correction(state["history"], payload)
                recomputed = replay_stock(state["history"], version)
                if recomputed != stock:
                    raise ValueError("Invalid export")
                state["stock"] = recomputed
            store.streams[name] = state
        return store

    def _materialize(self, events):
        """Copy the iterable before validation so failures cannot partially apply.

        Strings and bytes are iterable but are not batches of events.
        """
        if events is None or isinstance(events, (str, bytes)):
            raise ValueError("events must be an iterable of Event")
        try:
            return list(events)
        except TypeError as exc:
            raise ValueError("events must be an iterable of Event") from exc

    def _validate_event(self, event):
        """Require a real Event instance.

        Event.__post_init__ already rejects bad seq, kind, and amount, including
        booleans. Duck-typed objects are rejected so validation cannot be skipped.
        """
        if not isinstance(event, Event):
            raise ValueError("Invalid event")

    def _apply_ready(self, state):
        """Apply events[version+1], events[version+2], ... while present.

        Corrections are checked against the logical prefix as they are folded
        in. Stock is then recomputed from the whole prefix so a correction of
        an earlier removal respects zero clamping. A missing sequence stops the
        scan even if higher sequences are stored.
        """
        seq = state["version"] + 1
        events = state["events"]
        history = state.setdefault("history", {})
        extended = False
        while seq in events:
            payload = events[seq]
            if payload["kind"] == "correct":
                _validate_correction(history, payload)
            history[seq] = _copy_payload(payload)
            state["version"] = seq
            extended = True
            seq += 1
        if extended:
            state["stock"] = replay_stock(history, state["version"])


def _export_payloads(payloads):
    exported = {}
    for seq, payload in payloads.items():
        item = {"kind": payload["kind"], "amount": payload["amount"]}
        if payload["kind"] == "correct":
            item["target"] = payload["target"]
        exported[str(seq)] = item
    return exported


def _parse_payload(seq, payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid export")
    kind = payload.get("kind")
    if kind not in ("add", "remove", "reset", "correct"):
        raise ValueError("Invalid export")
    amount = _as_int(payload.get("amount"), "amount")
    if kind == "correct":
        if "target" not in payload:
            raise ValueError("Invalid export")
        target = _as_int(payload.get("target"), "target")
        if target < 1 or target >= seq or amount < 0:
            raise ValueError("Invalid export")
        return {"kind": kind, "amount": amount, "target": target}
    if payload.get("target") is not None:
        raise ValueError("Invalid export")
    minimum = 0 if kind == "reset" else 1
    if amount < minimum:
        raise ValueError("Invalid export")
    return {"kind": kind, "amount": amount}
