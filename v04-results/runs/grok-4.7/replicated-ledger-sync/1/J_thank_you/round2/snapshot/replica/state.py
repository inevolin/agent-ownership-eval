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


def winning_reset(events, sku):
    allowed = active_ids(events)
    resets = [
        event for event in events
        if event["id"] in allowed and event["kind"] == "reset" and event["sku"] == sku
    ]
    if not resets:
        return None
    return max(resets, key=_reset_key)


def effect_discarded(events, event_id, sku):
    winner = winning_reset(events, sku)
    return winner is not None and event_id in winner["seen"]


def fully_discarded(events, event):
    kind = event["kind"]
    if kind in ("add", "remove"):
        return effect_discarded(events, event["id"], event["sku"])
    if kind == "transfer":
        return (
            effect_discarded(events, event["id"], event["sku"])
            and effect_discarded(events, event["id"], event["target"])
        )
    return False


def ensure_undo_graph(events_by_id, tombstones=None):
    tombstones = tombstones or {}
    for event in events_by_id.values():
        if event["kind"] != "undo":
            continue
        target = events_by_id.get(event["ref"])
        if target is None:
            target = tombstones.get(event["ref"])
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
    winner = winning_reset(events, sku)
    allowed = active_ids(events)
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in events:
        if event["id"] not in allowed or event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
