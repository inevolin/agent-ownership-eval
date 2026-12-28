from .effects import delta

def _active_ids(events):
    by_id = {event["id"]: event for event in events}
    pointed = {}
    for event in events:
        if event["kind"] == "undo":
            pointed.setdefault(event["ref"], []).append(event["id"])
    memo = {}
    visiting = set()

    def active(event_id):
        if event_id in memo:
            return memo[event_id]
        if event_id in visiting:
            return False
        visiting.add(event_id)
        memo[event_id] = not any(
            active(undo_id) for undo_id in pointed.get(event_id, []) if undo_id in by_id
        )
        visiting.remove(event_id)
        return memo[event_id]

    return {event["id"] for event in events if active(event["id"])}

def _active(events):
    active_ids = _active_ids(events)
    return [event for event in events if event["id"] in active_ids]

def observed_ids(events, winner):
    """Ids causally observed by a reset, including nested seen lists.

    A delayed event may be named only in the seen list of an earlier reset that
    the winner observed. Those effects must stay discarded once the body arrives.
    """
    by_id = {event["id"]: event for event in events}
    seen = set()
    stack = list(winner.get("seen") or [])
    while stack:
        item = stack.pop()
        if item in seen:
            continue
        seen.add(item)
        body = by_id.get(item)
        if body is not None:
            stack.extend(body.get("seen") or [])
    return seen

def winning_reset(events, sku):
    resets = [
        event for event in _active(events)
        if event["kind"] == "reset" and event["sku"] == sku
    ]
    if not resets:
        return None
    return max(resets, key=lambda event: (event["lamport"], event["node"], event["counter"]))

def stock(events, sku):
    active = _active(events)
    winner = winning_reset(events, sku)
    total = winner["amount"] if winner else 0
    seen = observed_ids(events, winner) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in active:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total

def redundant_delta(event, events):
    """True when every SKU this delta affects has discarded it via its winning reset."""
    if event["kind"] not in ("add", "remove", "transfer"):
        return False
    skus = [event["sku"]]
    if event["kind"] == "transfer":
        skus.append(event["target"])
    for sku in skus:
        winner = winning_reset(events, sku)
        if winner is None or event["id"] not in observed_ids(events, winner):
            return False
    return True
