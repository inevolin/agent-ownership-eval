from .effects import delta


def _active(events):
    undos = {}
    for event in events:
        if event.get("kind") == "undo":
            undos.setdefault(event.get("ref"), []).append(event["id"])
    by_id = {event["id"]: event for event in events}
    memo = {}

    def active(event_id):
        if event_id in memo:
            return memo[event_id]
        # Assume active while walking so a cycle cannot recurse forever.
        memo[event_id] = True
        refs = undos.get(event_id, [])
        memo[event_id] = not any(active(uid) for uid in refs if uid in by_id)
        return memo[event_id]

    return {event["id"] for event in events if active(event["id"])}


def _winner(events, sku, active):
    resets = [
        event for event in events
        if event["id"] in active and event["kind"] == "reset" and event["sku"] == sku
    ]
    if not resets:
        return None
    return max(resets, key=lambda event: (event["lamport"], event["node"], event["counter"]))


def observed_ids(events, winner):
    """Ids whose effects the winning reset has observed, directly or transitively.

    A delayed event may be absent when a later reset is created, so it appears
    only in the seen-set of an earlier reset. Walking that chain keeps every
    replica from applying the same effect twice.
    """
    if winner is None:
        return set()
    by_id = {event["id"]: event for event in events}
    observed = set()
    stack = list(winner.get("seen") or [])
    while stack:
        event_id = stack.pop()
        if event_id in observed:
            continue
        observed.add(event_id)
        event = by_id.get(event_id)
        if event:
            stack.extend(event.get("seen") or [])
    return observed


def discarded_delta_ids(events):
    """Delta events whose effects are discarded for every SKU they affect."""
    active = _active(events)
    observed = {}

    def observed_for(sku):
        if sku not in observed:
            observed[sku] = observed_ids(events, _winner(events, sku, active))
        return observed[sku]

    removed = set()
    for event in events:
        kind = event["kind"]
        if kind in ("add", "remove"):
            if event["id"] in observed_for(event["sku"]):
                removed.add(event["id"])
        elif kind == "transfer":
            if (
                event["id"] in observed_for(event["sku"])
                and event["id"] in observed_for(event["target"])
            ):
                removed.add(event["id"])
    return removed


def stock(events, sku):
    active = _active(events)
    winner = _winner(events, sku, active)
    total = winner["amount"] if winner else 0
    observed = observed_ids(events, winner)
    for event in events:
        if event["id"] not in active or event["id"] in observed:
            continue
        total += delta(event, sku)
    return total
