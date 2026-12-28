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
    kind = event.get("kind")
    if kind == "undo":
        if set(event) != required | {"ref"}:
            raise ValueError("Invalid event fields")
    elif set(event) != required:
        raise ValueError("Invalid event fields")
    if not isinstance(event["node"], str) or not event["node"]:
        raise ValueError("Invalid node")
    quantity(event["counter"])
    quantity(event["lamport"])
    if event["id"] != f'{event["node"]}:{event["counter"]}':
        raise ValueError("Invalid id")
    if kind not in ("add", "remove", "transfer", "reset", "undo"):
        raise ValueError("Invalid kind")
    if kind == "undo":
        if isinstance(event["amount"], bool) or event["amount"] != 0:
            raise ValueError("Invalid quantity")
        if event["sku"] != "":
            raise ValueError("Invalid sku")
        if event["target"] is not None:
            raise ValueError("Unexpected target")
        if event["seen"] != []:
            raise ValueError("Invalid context")
        if not isinstance(event["ref"], str) or not event["ref"]:
            raise ValueError("Invalid ref")
    else:
        quantity(event["amount"], zero=kind == "reset")
        if not isinstance(event["sku"], str):
            raise ValueError("Invalid sku")
        if kind == "transfer":
            if not isinstance(event["target"], str) or event["target"] == event["sku"]:
                raise ValueError("Invalid transfer")
        elif event["target"] is not None:
            raise ValueError("Unexpected target")
        if not isinstance(event["seen"], list) or any(not isinstance(x, str) for x in event["seen"]):
            raise ValueError("Invalid context")
