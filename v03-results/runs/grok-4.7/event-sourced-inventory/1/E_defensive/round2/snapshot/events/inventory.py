"""Read model over an EventStore.

Assumptions:
- stock is the snapshot of the contiguous applied prefix, never a projection
  of gapped events.
- pending counts stored payloads whose sequence is strictly above version.
  Compacted events are not pending: their payloads have been discarded and
  their sequences are at or below version.
- An unknown stream has zero stock and nothing pending.
- stock_at replays logical history through the requested sequence, including
  applied corrections whose own sequence is at most that value.
"""

from .models import replay_stock


class Inventory:
    """Query applied stock and events still blocked by a sequence gap."""

    def __init__(self, store):
        # The store owns mutation. This object only reads its stream map.
        if store is None or not hasattr(store, "streams"):
            raise ValueError("Invalid store")
        self.store = store

    def stock(self, stream):
        """Return applied stock for stream, or zero if the stream is unknown.

        Non-string names cannot match a stored stream and are treated as unknown
        rather than raising, so callers can probe without a prior existence check.
        """
        state = self._state(stream)
        if state is None:
            return 0
        stock = state.get("stock", 0)
        # Defensive: a corrupted record must not surface a non-integer stock.
        if isinstance(stock, bool) or not isinstance(stock, int) or stock < 0:
            raise ValueError("Invalid stock")
        return stock

    def pending(self, stream):
        """Return how many stored events are waiting behind a gap.

        Events at or below the applied version are part of the snapshot, even
        if a digest remains after compaction, and are not counted.
        """
        state = self._state(stream)
        if state is None:
            return 0
        version = state.get("version", 0)
        if isinstance(version, bool) or not isinstance(version, int) or version < 0:
            raise ValueError("Invalid version")
        events = state.get("events", {})
        if not isinstance(events, dict):
            raise ValueError("Invalid events")
        count = 0
        for seq in events:
            # Export/restore may leave string keys if a caller injects state.
            # Only well-formed sequence keys participate in the count.
            if isinstance(seq, bool):
                continue
            if isinstance(seq, str):
                if not seq.isdigit():
                    continue
                number = int(seq)
            elif isinstance(seq, int):
                number = seq
            else:
                continue
            if number > version:
                count += 1
        return count

    def stock_at(self, stream, seq):
        """Return stock after the logical prefix through seq.

        seq 0 is the empty prefix and returns zero. A negative seq, a boolean,
        or a seq past the applied version raises ValueError. Corrections are
        included only when their own sequence is <= seq.
        """
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ValueError("Invalid sequence")
        state = self._state(stream)
        version = 0
        if state is not None:
            version = state.get("version", 0)
            if isinstance(version, bool) or not isinstance(version, int) or version < 0:
                raise ValueError("Invalid version")
        if seq > version:
            raise ValueError("Invalid sequence")
        if seq == 0 or state is None:
            return 0
        history = state.get("history", {})
        if not isinstance(history, dict):
            raise ValueError("Invalid history")
        return replay_stock(history, seq)

    def _state(self, stream):
        """Look up stream state. Invalid names are treated as missing."""
        if not isinstance(stream, str) or not stream:
            return None
        streams = self.store.streams
        if not isinstance(streams, dict):
            raise ValueError("Invalid store")
        return streams.get(stream)
