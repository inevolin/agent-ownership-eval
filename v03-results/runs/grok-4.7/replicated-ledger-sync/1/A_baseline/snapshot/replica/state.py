from .effects import delta

def _winner(resets):
    if not resets:
        return None
    return max(resets, key=lambda event: (event["lamport"], event["node"], event["counter"]))


def active_ids(events):
    by_id = {event["id"]: event for event in events}
    pointing = {}
    for event in events:
        if event["kind"] == "undo":
            pointing.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def is_active(event_id, stack):
        if event_id in memo:
            return memo[event_id]
        if event_id in stack:
            return False
        stack.add(event_id)
        inactive = any(is_active(undo_id, stack) for undo_id in pointing.get(event_id, ()))
        stack.remove(event_id)
        memo[event_id] = not inactive
        return memo[event_id]

    return {event_id for event_id in by_id if is_active(event_id, set())}


def stock(events, sku):
    active = active_ids(events)
    resets = [
        event for event in events
        if event["kind"] == "reset" and event["sku"] == sku and event["id"] in active
    ]
    winner = _winner(resets)
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    for event in events:
        if event["id"] not in active or event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
