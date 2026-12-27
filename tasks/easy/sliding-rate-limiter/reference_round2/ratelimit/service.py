class Service:
    def __init__(self, limiter):
        self.limiter = limiter

    def handle(self, user, now, cost=1):
        allowed = self.limiter.allow(user, now, cost=cost)
        return {"allowed": allowed, "remaining": self.limiter.remaining(user, now), "retry_after": self.limiter.retry_after(user, now, cost=cost)}
