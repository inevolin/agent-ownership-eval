from .window import Window

class RateLimiter:
    def __init__(self, limit, window):
        self.limit = limit
        self.window = window
        self.windows = {}

    def _get(self, key, now):
        state = self.windows.setdefault(key, Window())
        bucket = int(now // self.window)
        if state.bucket != bucket:
            state.bucket = bucket
            state.count = 0
        return state

    def allow(self, key, now, cost=1):
        state = self._get(key, now)
        if state.count + cost > self.limit:
            return False
        state.count += cost
        return True

    def remaining(self, key, now):
        return self.limit - self._get(key, now).count
