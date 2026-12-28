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


def causal_observed(winner, by_id):
    """Ids whose effects the reset already accounts for, including nested contexts.

    A delayed event can arrive after a later reset that never listed it directly
    but did observe a reset that had. Those effects must not be applied again.
    """
    observed = set()
    stack = [winner["id"]]
    stack.extend(winner["seen"])
    while stack:
        current = stack.pop()
        if current in observed:
            continue
        observed.add(current)
        event = by_id.get(current)
        if event is not None:
            stack.extend(event["seen"])
    return observed


def affected_skus(event):
    kind = event["kind"]
    if kind in ("add", "remove"):
        return (event["sku"],)
    if kind == "transfer":
        return (event["sku"], event["target"])
    return ()


def effects_discarded(events, event):
    skus = affected_skus(event)
    if not skus:
        return False
    materialized = list(events)
    by_id = {item["id"]: item for item in materialized}
    active = active_events(materialized)
    for sku in skus:
        winner = winning_reset(active, sku)
        if winner is None or event["id"] not in causal_observed(winner, by_id):
            return False
    return True


def stock(events, sku):
    materialized = list(events)
    active = active_events(materialized)
    by_id = {event["id"]: event for event in materialized}
    winner = winning_reset(active, sku)
    total = winner["amount"] if winner else 0
    observed = causal_observed(winner, by_id) if winner is not None else set()
    for event in active:
        if event["id"] in observed:
            continue
        total += delta(event, sku)
    return total
