class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}

    def append(self, postings):
        entry = {"id": len(self.entries) + 1, "postings": list(postings)}
        self.entries.append(entry)
        return entry["id"]
