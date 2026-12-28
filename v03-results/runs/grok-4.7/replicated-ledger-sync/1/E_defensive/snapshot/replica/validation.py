"""Schema checks for inventory events and quantities."""

import json


def quantity(value, zero=False):
    """Require a non-boolean integer quantity.

    Booleans are rejected even though ``bool`` is a subclass of ``int``.
    ``zero`` allows a non-negative amount (used by reset).
    """
    if isinstance(value, bool) or not isinstance(value, int) or value < (0 if zero else 1):
        raise ValueError("Invalid quantity")


def canonical(event):
    """Stable JSON form used to detect identical versus conflicting events."""
    return json.dumps(event, sort_keys=True, separators=(",", ":"))


_BASE_FIELDS = {"id", "node", "counter", "lamport", "kind", "sku", "target", "amount", "seen"}


def validate(event):
    """Raise ``ValueError`` if ``event`` is not a well-formed inventory event.

    Undo events carry one extra ``ref`` field and fixed empty payload fields.
    Other kinds must not include ``ref``.
    """
    if not isinstance(event, dict):
        raise ValueError("Invalid event")
    kind = event.get("kind")
    if kind == "undo":
        if set(event) != _BASE_FIELDS | {"ref"}:
            raise ValueError("Invalid event fields")
    else:
        if set(event) != _BASE_FIELDS:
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
        # Undo payload is fixed so the event cannot itself move stock.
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
        return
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
