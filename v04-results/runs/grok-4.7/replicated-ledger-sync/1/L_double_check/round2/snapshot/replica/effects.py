def delta(event, sku):
    kind = event["kind"]
    if kind == "add" and event["sku"] == sku:
        return event["amount"]
    if kind == "remove" and event["sku"] == sku:
        return -event["amount"]
    if kind == "transfer":
        if event["sku"] == sku:
            return -event["amount"]
        if event["target"] == sku:
            return event["amount"]
    return 0
