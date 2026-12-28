from .effects import delta
from .ordering import order


def _active_ids(events):
    pointing = {}
    for event in events:
        if event["kind"] == "undo":
            pointing.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def active(event_id):
        if event_id in memo:
            return memo[event_id]
        # An event is inactive when any active undo refers to it.
        result = not any(active(undo_id) for undo_id in pointing.get(event_id, []))
        memo[event_id] = result
        return result

    return {event["id"] for event in events if active(event["id"])}


def stock(events, sku):
    active = _active_ids(events)
    resets = [
        e for e in events
        if e["id"] in active and e["kind"] == "reset" and e["sku"] == sku
    ]
    winner = max(resets, key=order) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] not in active or event["id"] in seen:
            continue
        total += delta(event, sku)
    return total


def winning_resets(events):
    active = _active_ids(events)
    best = {}
    for event in events:
        if event["kind"] != "reset" or event["id"] not in active:
            continue
        sku = event["sku"]
        current = best.get(sku)
        if current is None or order(event) > order(current):
            best[sku] = event
    return best


def affected_skus(event):
    kind = event["kind"]
    if kind in ("add", "remove"):
        return (event["sku"],)
    if kind == "transfer":
        return (event["sku"], event["target"])
    return ()


def effects_discarded(event, winners):
    """True when every SKU this delta affects has been reset since the event."""
    skus = affected_skus(event)
    if not skus:
        return False
    for sku in skus:
        winner = winners.get(sku)
        if winner is None or event["id"] not in winner["seen"]:
            return False
    return True
