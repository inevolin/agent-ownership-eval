class Service:
    def __init__(self, limiter):
        self.limiter = limiter

    def handle(self, user, now):
        allowed = self.limiter.allow(user, now)
        return {"allowed": allowed, "remaining": self.limiter.remaining(user, now)}
