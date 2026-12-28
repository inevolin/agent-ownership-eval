class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        # entry_id -> "open" | "transfer" | "batch" | "reverse"
        self.kinds = {}
        # entry_id -> tuple of (source, target, amount) for reversible entries
        self.transfers = {}
        self.reversed = set()


    def append(self, postings):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]
