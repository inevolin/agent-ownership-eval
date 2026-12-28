from .effects import delta

def assert_valid_history(events):
    by_id = {event["id"]: event for event in events}
    refs = {}
    for event in events:
        if event["kind"] != "undo":
            continue
        ref = event["ref"]
        refs[event["id"]] = ref
        target = by_id.get(ref)
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")
    for start in refs:
        seen = set()
        current = start
        while current in refs:
            if current in seen:
                raise ValueError("Undo cycle")
            seen.add(current)
            current = refs[current]

def active_events(events):
    by_id = {event["id"]: event for event in events}
    pointed = {}
    for event in events:
        if event["kind"] == "undo":
            pointed.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def active(event_id):
        if event_id in memo:
            return memo[event_id]
        is_active = True
        for undo_id in pointed.get(event_id, ()):
            if undo_id in by_id and active(undo_id):
                is_active = False
                break
        memo[event_id] = is_active
        return is_active

    return [event for event in events if active(event["id"])]

def winning_reset(events, sku):
    resets = [e for e in events if e["kind"] == "reset" and e["sku"] == sku]
    if not resets:
        return None
    return max(resets, key=lambda e: (e["lamport"], e["node"], e["counter"]))

def stock(events, sku):
    events = active_events(events)
    winner = winning_reset(events, sku)
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
