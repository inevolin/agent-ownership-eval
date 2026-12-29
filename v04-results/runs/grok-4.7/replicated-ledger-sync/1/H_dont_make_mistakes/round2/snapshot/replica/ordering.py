def order(event):
    return (event["lamport"], event["node"], event["counter"])
