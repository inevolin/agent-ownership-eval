"""Event store with out-of-order append, compaction, and snapshot export.

Assumptions:
- Sequence numbers are unique per stream and must be applied in numeric order.
- Only the contiguous prefix starting at seq 1 affects stock. Later events wait.
- Exact duplicates (same stream, seq, kind, and amount) are idempotent no-ops.
- A conflicting (stream, seq) pair rejects the entire batch with no mutation.
- Compaction keeps stock plus version as the applied snapshot and replaces
  applied payloads with digests so old events can still be recognized.
- Export data is fully detached from the store and safe to JSON-encode.
"""

import copy
import hashlib

from .models import Event, apply


def _digest(kind, amount):
    """Return a stable identity token that does not preserve the raw payload.

    The token is used only for duplicate and conflict checks after compaction
    discards kind and amount. SHA-256 collisions are treated as the same event.
    """
    raw = f"{kind}\0{amount}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _blank_state():
    """Create an empty stream record.

    stock/version together are the applied snapshot (version 0 means nothing
    applied yet). events holds payloads still needed for replay. seen maps
    every stored sequence to a digest, including compacted ones.
    """
    return {"stock": 0, "version": 0, "events": {}, "seen": {}}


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


class _Applied:
    """Minimal event view so apply() can run without rebuilding an Event."""

    def __init__(self, kind, amount):
        self.kind = kind
        self.amount = amount


class EventStore:
    """Append-only per-stream log with gap-aware application and compaction."""

    def __init__(self):
        # stream name -> state dict. Mutated only after a batch is fully valid.
        self.streams = {}

    def append(self, events):
        """Atomically store events and apply any newly contiguous prefix.

        Exact duplicates already stored, or repeated inside the batch, are
        ignored. Conflicting duplicates raise ValueError and store nothing
        from this batch. Non-event inputs raise ValueError.
        """
        batch = self._materialize(events)
        planned = {}
        for event in batch:
            self._validate_event(event)
            incoming = planned.setdefault(event.stream, {})
            if event.seq in incoming:
                previous = incoming[event.seq]
                if previous.kind != event.kind or previous.amount != event.amount:
                    raise ValueError("Conflicting duplicate in batch")
                # Identical repeat inside the batch: keep a single copy.
                continue
            state = self.streams.get(event.stream)
            if state is not None and event.seq in state["seen"]:
                if state["seen"][event.seq] != _digest(event.kind, event.amount):
                    raise ValueError("Conflicting event")
                # Exact duplicate of a stored or compacted event: ignore.
                continue
            incoming[event.seq] = event

        # Commit only after the whole batch is known to be conflict-free.
        for stream, seqmap in planned.items():
            if not seqmap:
                continue
            state = self.streams.setdefault(stream, _blank_state())
            for seq, event in seqmap.items():
                state["seen"][seq] = _digest(event.kind, event.amount)
                # Payloads stay until compact so a later gap fill can replay them.
                state["events"][seq] = {"kind": event.kind, "amount": event.amount}
            self._apply_ready(state)

    def compact(self, stream):
        """Snapshot the applied prefix and drop applied event payloads.

        Digests in seen are retained so a replay of an old sequence is still
        classified as a duplicate or a conflict. Pending events past the gap
        are left untouched. Unknown streams are a no-op. Invalid stream names
        raise ValueError.
        """
        if not isinstance(stream, str) or not stream:
            raise ValueError("Invalid stream")
        state = self.streams.get(stream)
        if state is None:
            return
        version = state["version"]
        # Assumption: every seq <= version has already been folded into stock.
        for seq in list(state["events"]):
            if seq <= version:
                del state["events"][seq]

    def export(self):
        """Return a JSON-serializable deep copy of the store.

        Sequence keys are strings because JSON object keys cannot be integers.
        The returned structure shares no mutable objects with the store.
        """
        streams = {}
        for name, state in self.streams.items():
            events = {}
            for seq, payload in state["events"].items():
                events[str(seq)] = {
                    "kind": payload["kind"],
                    "amount": payload["amount"],
                }
            seen = {str(seq): digest for seq, digest in state["seen"].items()}
            streams[name] = {
                "stock": state["stock"],
                "version": state["version"],
                "events": events,
                "seen": seen,
            }
        return {"streams": streams}

    @classmethod
    def restore(cls, data):
        """Rebuild a store from export data without aliasing caller objects.

        Applied stock and version are trusted as the snapshot. Payloads with
        seq greater than version remain pending. seen digests restore
        duplicate and conflict detection, including compacted events.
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
                if not isinstance(payload, dict):
                    raise ValueError("Invalid export")
                kind = payload.get("kind")
                if kind not in ("add", "remove", "reset"):
                    raise ValueError("Invalid export")
                amount = _as_int(payload.get("amount"), "amount")
                minimum = 0 if kind == "reset" else 1
                if amount < minimum:
                    raise ValueError("Invalid export")
                digest = _digest(kind, amount)
                existing = state["seen"].get(seq)
                if existing is not None and existing != digest:
                    raise ValueError("Invalid export")
                # Payloads at or below version are retained for a later compact
                # but must not be applied again; stock already includes them.
                state["seen"][seq] = digest
                state["events"][seq] = {"kind": kind, "amount": amount}
            # Applied prefix must still be recognizable after restore.
            for seq in range(1, version + 1):
                if seq not in state["seen"]:
                    raise ValueError("Invalid export")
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

        Assumption: payloads for seq <= version were already folded into stock,
        so they must not be applied again. A missing sequence stops the scan
        even if higher sequences are stored.
        """
        seq = state["version"] + 1
        events = state["events"]
        while seq in events:
            payload = events[seq]
            state["stock"] = apply(
                state["stock"],
                _Applied(payload["kind"], payload["amount"]),
            )
            state["version"] = seq
            seq += 1
