import json

def quantity(value, zero=False):
    if isinstance(value, bool) or not isinstance(value, int) or value < (0 if zero else 1):
        raise ValueError("Invalid quantity")

def canonical(event):
    return json.dumps(event, sort_keys=True, separators=(",", ":"))

def validate(event):
    if not isinstance(event, dict):
        raise ValueError("Invalid event")
    required = {"id", "node", "counter", "lamport", "kind", "sku", "target", "amount", "seen"}
    if set(event) != required:
        raise ValueError("Invalid event fields")
    if not isinstance(event["node"], str) or not event["node"]:
        raise ValueError("Invalid node")
    quantity(event["counter"])
    quantity(event["lamport"])
    if event["id"] != f'{event["node"]}:{event["counter"]}':
        raise ValueError("Invalid id")
    if event["kind"] not in ("add", "remove", "transfer", "reset"):
        raise ValueError("Invalid kind")
    quantity(event["amount"], zero=event["kind"] == "reset")
    if not isinstance(event["sku"], str):
        raise ValueError("Invalid sku")
    if event["kind"] == "transfer":
        if not isinstance(event["target"], str) or event["target"] == event["sku"]:
            raise ValueError("Invalid transfer")
    elif event["target"] is not None:
        raise ValueError("Unexpected target")
    if not isinstance(event["seen"], list) or any(not isinstance(x, str) for x in event["seen"]):
        raise ValueError("Invalid context")

_validate_original = validate

def validate(event):
    if isinstance(event, dict) and event.get("kind") == "undo":
        required = {"id", "node", "counter", "lamport", "kind", "sku", "target", "amount", "seen", "ref"}
        if set(event) != required:
            raise ValueError("Invalid undo fields")
        if not isinstance(event["ref"], str) or not event["ref"] or event["ref"] == event["id"]:
            raise ValueError("Invalid undo reference")
        if event["sku"] != "" or event["target"] is not None or type(event["amount"]) is not int or event["amount"] != 0 or event["seen"] != []:
            raise ValueError("Invalid undo event")
        base = {k: v for k, v in event.items() if k != "ref"}
        base.update(kind="add", sku="", amount=1)
        _validate_original(base)
        return
    _validate_original(event)

def check_undo_graph(events):
    for key in events:
        seen = set()
        current = key
        while current in events and events[current].get("kind") == "undo":
            if current in seen:
                raise ValueError("Undo cycle")
            seen.add(current)
            current = events[current]["ref"]
        target = events.get(current)
        if seen and target is not None and target.get("kind") == "reset":
            raise ValueError("Reset events cannot be undone")
