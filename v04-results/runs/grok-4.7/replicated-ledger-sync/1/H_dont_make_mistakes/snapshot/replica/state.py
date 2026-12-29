from .effects import delta

def active_events(events):
    refs = {}
    for event in events:
        if event["kind"] == "undo":
            refs.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def active(event_id):
        if event_id in memo:
            return memo[event_id]
        memo[event_id] = True
        for undo_id in refs.get(event_id, ()):
            if active(undo_id):
                memo[event_id] = False
                return False
        return True

    return [event for event in events if active(event["id"])]

def stock(events, sku):
    events = active_events(events)
    resets = [e for e in events if e["kind"] == "reset" and e["sku"] == sku]
    winner = max(resets, key=lambda e: (e["lamport"], e["node"], e["counter"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
