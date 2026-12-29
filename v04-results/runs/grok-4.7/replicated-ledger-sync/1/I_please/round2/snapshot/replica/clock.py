class Clock:
    def __init__(self, node):
        self.node = node
        self._counter = 0
        self._lamport = 0

    def observe(self, events):
        for event in events:
            if event["node"] == self.node:
                if event["counter"] > self._counter:
                    self._counter = event["counter"]
            if event["lamport"] > self._lamport:
                self._lamport = event["lamport"]

    def next(self):
        self._counter += 1
        self._lamport += 1
        return self._counter, self._lamport
