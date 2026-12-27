class Storage:
    def __init__(self):
        self.balances = {}
        self.entries = []
        self.requests = {}
        self.next_entry_id = 1

    def append(self, postings):
        entry_id = self.next_entry_id
        self.next_entry_id += 1
        entry = {"id": entry_id, "postings": list(postings)}
        self.entries.append(entry)
        return entry_id
