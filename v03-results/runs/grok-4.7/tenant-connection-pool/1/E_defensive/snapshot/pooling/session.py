"""Run a callback while holding a pooled lease."""


class Session:
    """Acquires a lease from a pool for the duration of a callback."""

    def __init__(self, pool):
        self.pool = pool

    def run(self, tenant, count, callback, timeout=None):
        """Acquire ``count`` connections, call ``callback``, and always release.

        ``callback`` receives the lease's connection tuple. The lease is
        released even if ``callback`` raises. Acquisition errors propagate
        without a release (nothing was held).
        """
        lease = self.pool.acquire(tenant, count, timeout)
        try:
            return callback(lease.connections)
        finally:
            lease.release()
