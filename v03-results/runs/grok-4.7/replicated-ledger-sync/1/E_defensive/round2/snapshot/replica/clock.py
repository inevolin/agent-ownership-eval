"""Lamport and per-node counters for locally created events."""


class Clock:
    """Assigns unique local ids and Lamport timestamps.

    A local event's Lamport time is one greater than the maximum Lamport
    timestamp observed by the replica, including events received from peers.
    Counters are independent per node and start at 1.
    """

    def __init__(self, node):
        self.node = node

    def next(self, events, floor_counter=0, floor_lamport=0):
        """Return ``(counter, lamport)`` for the next local event.

        ``events`` must be every live event this replica has already
        observed. Floors cover events dropped by compaction so ids and
        Lamport timestamps are never reused.
        """
        counter = 1 + max(
            max(
                (e["counter"] for e in events if e["node"] == self.node),
                default=0,
            ),
            floor_counter,
        )
        # Observed means every stored event, not only events from this node.
        lamport = 1 + max(
            max((e["lamport"] for e in events), default=0),
            floor_lamport,
        )
        return counter, lamport
