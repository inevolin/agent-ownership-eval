from .effects import delta


def validate_undo_graph(events):
    by_id = {event["id"]: event for event in events}
    undos = {}
    for event in events:
        if event["kind"] != "undo":
            continue
        undos[event["id"]] = event["ref"]
        target = by_id.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")
    color = {}

    def visit(event_id):
        state = color.get(event_id)
        if state == "gray":
            raise ValueError("Undo cycle")
        if state == "black":
            return
        color[event_id] = "gray"
        ref = undos.get(event_id)
        if ref in undos:
            visit(ref)
        color[event_id] = "black"

    for event_id in undos:
        visit(event_id)


def active_events(events):
    referrers = {}
    for event in events:
        if event["kind"] == "undo":
            referrers.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def is_active(event_id):
        if event_id in memo:
            if memo[event_id] is None:
                raise ValueError("Undo cycle")
            return memo[event_id]
        memo[event_id] = None
        inactive = any(is_active(undo_id) for undo_id in referrers.get(event_id, []))
        memo[event_id] = not inactive
        return memo[event_id]

    return [event for event in events if is_active(event["id"])]


def stock(events, sku):
    events = active_events(events)
    resets = [event for event in events if event["kind"] == "reset" and event["sku"] == sku]
    winner = max(resets, key=lambda event: (event["lamport"], event["node"], event["counter"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total
