from .effects import delta


def validate_undo_graph(events):
    by_id = {event["id"]: event for event in events}
    undos = {}
    for event in events:
        if event["kind"] != "undo":
            continue
        undos[event["id"]] = event["ref"]
        target = by_id.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")
    color = {}

    def visit(event_id):
        state = color.get(event_id)
        if state == "gray":
            raise ValueError("Undo cycle")
        if state == "black":
            return
        color[event_id] = "gray"
        ref = undos.get(event_id)
        if ref in undos:
            visit(ref)
        color[event_id] = "black"

    for event_id in undos:
        visit(event_id)


def active_events(events):
    referrers = {}
    for event in events:
        if event["kind"] == "undo":
            referrers.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def is_active(event_id):
        if event_id in memo:
            if memo[event_id] is None:
                raise ValueError("Undo cycle")
            return memo[event_id]
        memo[event_id] = None
        inactive = any(is_active(undo_id) for undo_id in referrers.get(event_id, []))
        memo[event_id] = not inactive
        return memo[event_id]

    return [event for event in events if is_active(event["id"])]


def observed_ids(winner, by_id):
    """Ids causally observed by winner, including through nested reset contexts.

    A delayed event can arrive after a later reset that only recorded an
    intermediate reset. Following seen links keeps that event discarded so
    every replica computes the same stock from the same event set.
    """
    seen = set()
    stack = list(winner.get("seen") or [])
    while stack:
        event_id = stack.pop()
        if event_id in seen:
            continue
        seen.add(event_id)
        event = by_id.get(event_id)
        if event is not None:
            stack.extend(event.get("seen") or [])
    return seen


def _winner(resets):
    return max(resets, key=lambda event: (event["lamport"], event["node"], event["counter"]))


def winning_reset(events, sku, active=None):
    if active is None:
        active = active_events(events)
    resets = [event for event in active if event["kind"] == "reset" and event["sku"] == sku]
    if not resets:
        return None
    return _winner(resets)


def stock(events, sku):
    by_id = {event["id"]: event for event in events}
    active = active_events(events)
    winner = winning_reset(events, sku, active)
    total = winner["amount"] if winner else 0
    seen = observed_ids(winner, by_id) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in active:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total


def affected_skus(event):
    kind = event["kind"]
    if kind in ("add", "remove"):
        return (event["sku"],)
    if kind == "transfer":
        return (event["sku"], event["target"])
    return ()


def compaction_ids(events):
    """Delta events whose effects are discarded for every SKU they affect."""
    by_id = {event["id"]: event for event in events}
    active = active_events(events)
    observed_by_sku = {}

    def observed_for(sku):
        if sku not in observed_by_sku:
            winner = winning_reset(events, sku, active)
            if winner is None:
                observed_by_sku[sku] = None
            else:
                observed = observed_ids(winner, by_id)
                observed.add(winner["id"])
                observed_by_sku[sku] = observed
        return observed_by_sku[sku]

    removable = []
    for event in events:
        skus = affected_skus(event)
        if not skus:
            continue
        # Keep carriers of nested context; local deltas have empty seen.
        if event.get("seen"):
            continue
        if all((observed_for(sku) is not None and event["id"] in observed_for(sku)) for sku in skus):
            removable.append(event["id"])
    return removable
