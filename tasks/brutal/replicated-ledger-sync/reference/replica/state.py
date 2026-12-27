from .effects import delta

def active_events(events):
    by_id = {e["id"]: e for e in events}
    undos = {}
    for e in events:
        if e["kind"] == "undo":
            undos.setdefault(e["ref"], []).append(e["id"])
    memo = {}
    def active(key):
        if key not in memo:
            memo[key] = not any(active(u) for u in undos.get(key, []))
        return memo[key]
    return [e for e in events if e["kind"] != "undo" and active(e["id"])]

def stock(events, sku):
    events = active_events(events)
    resets = [e for e in events if e["kind"] == "reset" and e["sku"] == sku]
    winner = max(resets, key=lambda e: (e["lamport"], e["node"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    for event in events:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total
