class Clock:
    def __init__(self, node):
        self.node = node
        self.counter = 0
        self.lamport = 0

    def observe(self, events):
        for event in events:
            if event["node"] == self.node:
                self.counter = max(self.counter, event["counter"])
            self.lamport = max(self.lamport, event["lamport"])

    def next(self, events):
        self.observe(events)
        self.counter += 1
        self.lamport += 1
        return self.counter, self.lamport
