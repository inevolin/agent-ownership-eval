from .effects import delta


def _winner_key(event):
    return (event["lamport"], event["node"], event["counter"])


def active_events(events):
    undos = {}
    for event in events:
        if event["kind"] == "undo":
            undos.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def active(event_id, stack):
        if event_id in memo:
            return memo[event_id]
        if event_id in stack:
            return True
        stack.add(event_id)
        is_active = True
        for undo_id in undos.get(event_id, ()):
            if active(undo_id, stack):
                is_active = False
                break
        stack.remove(event_id)
        memo[event_id] = is_active
        return is_active

    return [event for event in events if active(event["id"], set())]


def winning_reset(events, sku):
    resets = [
        event for event in active_events(events)
        if event["kind"] == "reset" and event["sku"] == sku
    ]
    if not resets:
        return None
    return max(resets, key=_winner_key)


def observed_ids(events, sku):
    """Ids discarded for sku by the winning reset.

    Observation is transitive through same-SKU resets. A delayed event can
    arrive after a later reset has already observed the reset that discarded
    it; that later reset must still discard the delayed event.
    """
    events = active_events(events)
    winner = winning_reset(events, sku)
    if winner is None:
        return set()
    by_id = {event["id"]: event for event in events}
    seen = set()
    stack = [winner["id"]]
    while stack:
        event_id = stack.pop()
        if event_id in seen:
            continue
        seen.add(event_id)
        event = by_id.get(event_id)
        if event is not None and event["kind"] == "reset" and event["sku"] == sku:
            stack.extend(event["seen"])
    return seen


def stock(events, sku):
    events = active_events(events)
    winner = winning_reset(events, sku)
    total = winner["amount"] if winner else 0
    seen = observed_ids(events, sku)
    for event in events:
        if event["id"] in seen:
            continue
        total += delta(event, sku)
    return total


def removable_ids(events):
    observed = {}

    def discarded(sku):
        if sku not in observed:
            observed[sku] = observed_ids(events, sku)
        return observed[sku]

    remove = []
    for event in events:
        kind = event["kind"]
        if kind in ("add", "remove"):
            if event["id"] in discarded(event["sku"]):
                remove.append(event["id"])
        elif kind == "transfer":
            if (
                event["id"] in discarded(event["sku"])
                and event["id"] in discarded(event["target"])
            ):
                remove.append(event["id"])
    return remove
