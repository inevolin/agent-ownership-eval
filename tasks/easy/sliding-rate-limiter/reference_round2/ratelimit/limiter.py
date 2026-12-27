import math
from .window import Window

def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0

class RateLimiter:
    def __init__(self, limit, window):
        if not _positive_int(limit):
            raise ValueError("limit must be a positive integer")
        if isinstance(window, bool) or not isinstance(window, (int, float)) or not math.isfinite(window) or window <= 0:
            raise ValueError("window must be positive and finite")
        self.limit = limit
        self.window = window
        self.windows = {}

    def _get(self, key, now):
        if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now) or now < 0:
            raise ValueError("Invalid time")
        state = self.windows.get(key)
        if state is not None and state.last is not None and now < state.last:
            raise ValueError("Time moved backwards")
        if state is None:
            state = self.windows[key] = Window()
        state.advance(now, self.window)
        return state

    def allow(self, key, now, cost=1):
        if not _positive_int(cost) or cost > self.limit:
            raise ValueError("Invalid cost")
        state = self._get(key, now)
        if state.used() + cost > self.limit:
            return False
        state.events.append((now, cost))
        return True

    def retry_after(self, key, now, cost=1):
        if not _positive_int(cost) or cost > self.limit:
            raise ValueError("Invalid cost")
        state = self._get(key, now)
        used = state.used()
        if used + cost <= self.limit:
            return 0
        for timestamp, amount in state.events:
            used -= amount
            if used + cost <= self.limit:
                return timestamp + self.window - now
        raise AssertionError("Unreachable")

    def remaining(self, key, now):
        return self.limit - self._get(key, now).used()
