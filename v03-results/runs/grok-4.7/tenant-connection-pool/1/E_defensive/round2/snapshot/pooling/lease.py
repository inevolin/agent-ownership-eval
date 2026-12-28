"""Lease of connections drawn from a Pool."""


class Lease:
    """Exclusive hold on a tuple of connection ids.

    ``release`` is idempotent. The lease may be used as a context manager and
    always releases on exit, including when the body raises.
    """

    def __init__(self, pool, tenant, connections):
        self.pool = pool
        self.tenant = tenant
        # Tuple so callers cannot mutate the ids the pool will return.
        self.connections = tuple(connections)
        self.released = False

    def release(self):
        """Return every connection in this lease. Repeated calls do nothing."""
        self.pool._release(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.release()
        return False
