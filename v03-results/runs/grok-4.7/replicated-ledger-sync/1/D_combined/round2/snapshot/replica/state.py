from .effects import delta


def assert_undo_graph(events):
    by_id = {event["id"]: event for event in events}
    visiting = set()
    visited = set()

    def walk(event_id):
        if event_id in visited:
            return
        if event_id in visiting:
            raise ValueError("Undo cycle")
        event = by_id.get(event_id)
        if event is None or event["kind"] != "undo":
            return
        visiting.add(event_id)
        walk(event["ref"])
        visiting.remove(event_id)
        visited.add(event_id)

    for event in events:
        if event["kind"] != "undo":
            continue
        target = by_id.get(event["ref"])
        if target is not None and target["kind"] == "reset":
            raise ValueError("Undo refers to reset")
        walk(event["id"])


def active_ids(events):
    undoers = {}
    for event in events:
        if event["kind"] == "undo":
            undoers.setdefault(event["ref"], []).append(event["id"])
    memo = {}

    def active(event_id, stack):
        if event_id in memo:
            return memo[event_id]
        if event_id in stack:
            raise ValueError("Undo cycle")
        stack.add(event_id)
        undone = False
        for undo_id in undoers.get(event_id, ()):
            if active(undo_id, stack):
                undone = True
                break
        stack.remove(event_id)
        memo[event_id] = not undone
        return memo[event_id]

    return {event["id"] for event in events if active(event["id"], set())}


def winning_reset(events, sku):
    resets = [event for event in events if event["kind"] == "reset" and event["sku"] == sku]
    if not resets:
        return None
    return max(resets, key=lambda event: (event["lamport"], event["node"], event["counter"]))


def is_reset_discarded(events, event_id, sku):
    """True when the active winning reset for sku has observed event_id."""
    live = [event for event in events if event["id"] in active_ids(events)]
    winner = winning_reset(live, sku)
    if winner is None:
        return False
    return event_id in set(winner["seen"])



def stock(events, sku):
    live = [event for event in events if event["id"] in active_ids(events)]
    winner = winning_reset(live, sku)
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    for event in live:
        if event["id"] in seen:
            continue
        total += delta(event, sku)
    return total
