class Clock:
    def __init__(self, node):
        self.node = node
        self.counter = 0
        self.lamport = 0

    def observe(self, events):
        for event in events:
            lamport = event.get("lamport")
            if isinstance(lamport, int) and not isinstance(lamport, bool):
                self.lamport = max(self.lamport, lamport)
            if event.get("node") == self.node:
                counter = event.get("counter")
                if isinstance(counter, int) and not isinstance(counter, bool):
                    self.counter = max(self.counter, counter)

    def next(self):
        self.counter += 1
        self.lamport += 1
        return self.counter, self.lamport
