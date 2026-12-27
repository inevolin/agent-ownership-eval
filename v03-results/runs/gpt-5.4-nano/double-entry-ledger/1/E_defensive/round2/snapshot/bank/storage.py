class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        # Idempotency storage:
        # - requests[key] -> fingerprint (operation, payload)
        # - requests_entry_id[key] -> resulting entry id
        self.requests = {}
        self.requests_entry_id = {}

    def append(self, postings):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]
