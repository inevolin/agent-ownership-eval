from .effects import delta

def stock(events, sku):
    resets = [e for e in events if e["kind"] == "reset" and e["sku"] == sku]
    winner = max(resets, key=lambda e: (e["lamport"], e["node"])) if resets else None
    total = winner["amount"] if winner else 0
    seen = set(winner["seen"]) if winner else set()
    for event in events:
        if event["id"] not in seen:
            total += delta(event, sku)
    return total
