from .effects import delta

def stock(events, sku):
    events = [e for e in events if _active(e, events)]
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


def _active(event, events):
    undos = {}
    for item in events:
        if item["kind"] == "undo":
            undos.setdefault(item["ref"], []).append(item["id"])
    memo = {}

    def is_active(event_id):
        if event_id in memo:
            return memo[event_id]
        memo[event_id] = True
        referred = any(is_active(undo_id) for undo_id in undos.get(event_id, []))
        memo[event_id] = not referred
        return memo[event_id]

    return is_active(event["id"])
