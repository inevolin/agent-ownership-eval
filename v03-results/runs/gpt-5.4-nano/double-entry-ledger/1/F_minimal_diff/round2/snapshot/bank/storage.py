class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        # idempotency space: key -> (op, payload, entry_id)
        self.requests = {}
        # per-entry metadata for reversal reconstruction and validation
        # entry_id -> dict meta
        self.entry_meta = {}

    def append(self, postings, entry_meta=None):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        entry_id = entry["id"]
        if entry_meta is not None:
            self.entry_meta[entry_id] = entry_meta
        return entry_id
