class Clock:
    def __init__(self, node):
        self.node = node
        self.max_counter = 0
        self.max_lamport = 0

    def observe(self, events):
        for event in events:
            if event["lamport"] > self.max_lamport:
                self.max_lamport = event["lamport"]
            if event["node"] == self.node and event["counter"] > self.max_counter:
                self.max_counter = event["counter"]

    def next(self, events):
        self.observe(events)
        self.max_counter += 1
        self.max_lamport += 1
        return self.max_counter, self.max_lamport
