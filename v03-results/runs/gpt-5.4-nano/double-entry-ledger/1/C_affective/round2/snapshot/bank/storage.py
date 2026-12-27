class Storage:
    def __init__(self):
        self.balances = {}  # account -> balance (nonnegative int)
        self.entries = []   # list of journal entries
        self.requests = {}  # key -> (op, payload, entry_id)

    def append(self, postings):
        # entry ids must be consecutive and increasing starting at 1
        entry_id = len(self.entries) + 1
        entry = {"id": entry_id, "postings": list(postings)}
        self.entries.append(entry)
        return entry_id
