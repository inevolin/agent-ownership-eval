from .effects import delta


def _undo_refs(events):
    return {e["id"]: e["ref"] for e in events if e["kind"] == "undo"}


def assert_undo_graph(events):
    by_id = {e["id"]: e for e in events}
    refs = _undo_refs(events)
    for undo_id, target in refs.items():
        if target in by_id and by_id[target]["kind"] == "reset":
            raise ValueError("Cannot undo reset")
        seen = set()
        cur = undo_id
        while cur in refs:
            if cur in seen:
                raise ValueError("Undo cycle")
            seen.add(cur)
            cur = refs[cur]


def active_ids(events):
    refs = _undo_refs(events)
    pointed_by = {}
    for undo_id, target in refs.items():
        pointed_by.setdefault(target, []).append(undo_id)
    cache = {}

    def is_active(event_id):
        if event_id in cache:
            return cache[event_id]
        cache[event_id] = True
        for undo_id in pointed_by.get(event_id, []):
            if is_active(undo_id):
                cache[event_id] = False
                return False
        return True

    return {e["id"] for e in events if is_active(e["id"])}


def stock(events, sku):
    contributing = [e for e in events if e["id"] in active_ids(events)]
    resets = [e for e in contributing if e["kind"] == "reset" and e["sku"] == sku]
    winner = max(resets, key=lambda e: (e["lamport"], e["node"], e["counter"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    if winner is not None:
        seen.add(winner["id"])
    for event in contributing:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total
