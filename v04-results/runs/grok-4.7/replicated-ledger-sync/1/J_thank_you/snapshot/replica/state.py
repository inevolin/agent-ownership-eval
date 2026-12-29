from .effects import delta


def _reset_key(event):
    return (event["lamport"], event["node"])


def _referrers(events):
    refs = {}
    for event in events:
        if event["kind"] == "undo":
            refs.setdefault(event["ref"], []).append(event["id"])
    return refs


def active_ids(events):
    by_id = {event["id"]: event for event in events}
    refs = _referrers(events)
    memo = {}
    stack = set()

    def active(event_id):
        if event_id in memo:
            return memo[event_id]
        if event_id in stack:
            return False
        stack.add(event_id)
        result = not any(active(undo_id) for undo_id in refs.get(event_id, []))
        stack.remove(event_id)
        memo[event_id] = result
        return result

    return {event_id for event_id in by_id if active(event_id)}


def ensure_undo_graph(events_by_id):
    for event in events_by_id.values():
        if event["kind"] != "undo":
            continue
        target = events_by_id.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Cannot undo reset")

    color = {}

    def visit(event_id):
        color[event_id] = 1
        event = events_by_id.get(event_id)
        if event is not None and event["kind"] == "undo":
            nxt = event["ref"]
            state = color.get(nxt, 0)
            if state == 1:
                raise ValueError("Undo cycle")
            if state == 0:
                visit(nxt)
        color[event_id] = 2

    for event_id in events_by_id:
        if color.get(event_id, 0) == 0:
            visit(event_id)


def stock(events, sku):
    allowed = active_ids(events)
    events = [event for event in events if event["id"] in allowed]
    resets = [e for e in events if e["kind"] == "reset" and e["sku"] == sku]
    winner = max(resets, key=_reset_key) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
