class Lease:
    def __init__(self, pool, tenant, connections):
        self.pool = pool
        self.tenant = tenant
        self.connections = tuple(connections)
        self.released = False

    def release(self):
        self.pool._release(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.release()
        return False
