from collections import deque

class Window:
    def __init__(self):
        self.events = deque()
        self.last = None

    def advance(self, now, duration):
        self.last = now
        while self.events and self.events[0][0] <= now - duration:
            self.events.popleft()

    def used(self):
        return sum(cost for _, cost in self.events)
