"""Stock projection and undo-graph checks."""

from .effects import delta


def _reset_key(event):
    # Highest (lamport, node) wins. Counter is only a deterministic tie-break
    # if a malformed history repeats that pair on one node.
    return (event["lamport"], event["node"], event["counter"])


def assert_undo_graph(events):
    """Reject undo cycles and any undo that refers to a known reset.

    An undo whose target has not been received yet is retained. Cycles are
    detected only along undo-to-undo references (including a self-undo).
    """
    by_id = {event["id"]: event for event in events}
    for event in events:
        if event["kind"] != "undo":
            continue
        target = by_id.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")

    color = {}

    def visit(event_id):
        state = color.get(event_id)
        if state == "done":
            return
        if state == "visiting":
            raise ValueError("Undo cycle")
        event = by_id.get(event_id)
        if event is None or event["kind"] != "undo":
            color[event_id] = "done"
            return
        color[event_id] = "visiting"
        # Follow the reference only when it is itself an undo; other kinds
        # have no outgoing undo edge. A missing target cannot close a cycle.
        visit(event["ref"])
        color[event_id] = "done"

    for event in events:
        if event["kind"] == "undo":
            visit(event["id"])


def active_flags(events):
    """Map event id to whether that event currently contributes.

    An event is inactive when at least one active undo refers to it.
    Undoing an undo therefore restores the earlier event. Cycles must already
    have been rejected; this function assumes the undo graph is acyclic.
    """
    undos_of = {}
    for event in events:
        if event["kind"] == "undo":
            undos_of.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def is_active(event_id):
        if event_id in memo:
            return memo[event_id]
        # Placeholder stops accidental re-entry; a real cycle is a bug.
        memo[event_id] = True
        inactive = any(is_active(undo_id) for undo_id in undos_of.get(event_id, ()))
        memo[event_id] = not inactive
        return memo[event_id]

    return {event["id"]: is_active(event["id"]) for event in events}


def stock(events, sku):
    """Return the converged stock of ``sku``.

    Only active events contribute. The winning reset for a SKU is the active
    reset of that SKU with the highest ``(lamport, node)`` pair. Stock is
    that reset's amount, or zero when no active reset exists, plus delta
    effects from active events the winning reset did not observe. A transfer
    is applied independently to each SKU it touches. Negative totals are
    preserved; concurrent removals and undos are not clamped.
    """
    flags = active_flags(events)
    resets = [
        event
        for event in events
        if event["kind"] == "reset" and event["sku"] == sku and flags.get(event["id"], False)
    ]
    winner = max(resets, key=_reset_key) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    for event in events:
        if not flags.get(event["id"], False):
            continue
        # Observed events, including transfers, do not contribute to this SKU.
        if event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
