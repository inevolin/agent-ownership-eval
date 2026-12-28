from .effects import delta


def stock(events, sku):
    active = [event for event in events if _is_active(event["id"], events)]
    winner = winning_resets(active).get(sku)
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in active:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total


def winning_resets(events):
    active = [event for event in events if _is_active(event["id"], events)]
    winners = {}
    for event in active:
        if event["kind"] != "reset":
            continue
        current = winners.get(event["sku"])
        if current is None or _reset_key(event) > _reset_key(current):
            winners[event["sku"]] = event
    return winners


def _reset_key(event):
    return (event["lamport"], event["node"], event["counter"])


def _is_active(event_id, events):
    undos = {}
    for item in events:
        if item["kind"] == "undo":
            undos.setdefault(item["ref"], []).append(item["id"])
    memo = {}

    def is_active(event_id):
        if event_id in memo:
            return memo[event_id]
        # Cycles are rejected before events are stored. Marking in-progress
        # active would hide a cycle; leave it unset until the result is known.
        active_undo = False
        memo[event_id] = False
        for undo_id in undos.get(event_id, []):
            if is_active(undo_id):
                active_undo = True
                break
        memo[event_id] = not active_undo
        return memo[event_id]

    return is_active(event_id)
