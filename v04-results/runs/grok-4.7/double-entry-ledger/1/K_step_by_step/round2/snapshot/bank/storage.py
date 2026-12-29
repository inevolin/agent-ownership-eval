class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        # Parallel to entries: "open", "transfer", "batch", or "reverse".
        self.kinds = []
        # Original transfer operations for reversible entries; None otherwise.
        self.ops = []
        self.reversed = set()

    def append(self, postings, kind, ops):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        self.kinds.append(kind)
        self.ops.append(ops)
        return entry["id"]
