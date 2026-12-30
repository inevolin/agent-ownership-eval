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
        memo[event_id] = True
        refs = undos.get(event_id, [])
        memo[event_id] = not any(active(uid) for uid in refs if uid in by_id)
        return memo[event_id]

    return {event["id"] for event in events if active(event["id"])}


def stock(events, sku):
    active = _active(events)
    resets = [
        e for e in events
        if e["id"] in active and e["kind"] == "reset" and e["sku"] == sku
    ]
    winner = max(resets, key=lambda e: (e["lamport"], e["node"], e["counter"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    for event in events:
        if event["id"] not in active or event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
