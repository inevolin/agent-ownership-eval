from .effects import delta

def _active(events):
    by_id = {event["id"]: event for event in events}
    pointed = {}
    for event in events:
        if event["kind"] == "undo":
            pointed.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def active(event_id):
        if event_id not in memo:
            memo[event_id] = not any(
                active(undo_id) for undo_id in pointed.get(event_id, []) if undo_id in by_id
            )
        return memo[event_id]

    return [event for event in events if active(event["id"])]

def stock(events, sku):
    events = _active(events)
    resets = [e for e in events if e["kind"] == "reset" and e["sku"] == sku]
    winner = max(resets, key=lambda e: (e["lamport"], e["node"], e["counter"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total
