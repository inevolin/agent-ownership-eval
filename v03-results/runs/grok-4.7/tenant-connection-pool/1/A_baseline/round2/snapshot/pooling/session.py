class Session:
    def __init__(self, pool):
        self.pool = pool

    def run(self, tenant, count, callback, timeout=None):
        with self.pool.acquire(tenant, count, timeout) as lease:
            return callback(lease.connections)
