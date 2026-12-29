import threading
import time

from .lease import Lease


class _Waiter:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.connections = None


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        normalized = {}
        for tenant, limit in dict(quotas).items():
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("quota must be a positive integer")
            normalized[tenant] = limit
        self.capacity = capacity
        self.quotas = normalized
        self._free = list(range(capacity))
        self._active = {tenant: 0 for tenant in normalized}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("count must be a positive integer")
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds tenant quota or capacity")
        if timeout is not None:
            if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
                raise ValueError("timeout must be a non-negative number")
            if timeout < 0:
                raise ValueError("timeout must be non-negative")

        waiter = _Waiter(tenant, count)
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self._waiters.append(waiter)
            deadline = None if timeout is None else time.monotonic() + timeout
            try:
                while waiter.connections is None:
                    if self._closed:
                        raise RuntimeError("pool is closed")
                    self._grant_ready()
                    if waiter.connections is not None:
                        break
                    if deadline is not None:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("connection request timed out")
                        self._cv.wait(remaining)
                    else:
                        self._cv.wait()
            except BaseException:
                if waiter.connections is None and waiter in self._waiters:
                    self._waiters.remove(waiter)
                    self._grant_ready()
                raise
            return Lease(self, tenant, waiter.connections)

    def _grant_ready(self):
        """Grant FIFO waiters, skipping only quota-blocked earlier requests."""
        if self._closed:
            return
        index = 0
        granted_any = False
        while index < len(self._waiters):
            waiter = self._waiters[index]
            remaining_quota = self.quotas[waiter.tenant] - self._active[waiter.tenant]
            if waiter.count > remaining_quota:
                index += 1
                continue
            if len(self._free) < waiter.count:
                # Earlier request fits the tenant quota but not global capacity.
                break
            connections = [self._free.pop(0) for _ in range(waiter.count)]
            self._active[waiter.tenant] += waiter.count
            waiter.connections = tuple(connections)
            del self._waiters[index]
            granted_any = True
        if granted_any:
            self._cv.notify_all()

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            self._free.extend(lease.connections)
            self._free.sort()
            self._active[lease.tenant] -= len(lease.connections)
            lease.released = True
            self._grant_ready()
            self._cv.notify_all()

    def set_quota(self, tenant, quota):
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            # Recheck waiters: a lowered quota blocks that tenant without
            # revoking leases; a raised quota may unblock earlier requests.
            self._grant_ready()
            self._cv.notify_all()

    def close(self):
        with self._cv:
            if self._closed:
                return
            self._closed = True
            self._waiters.clear()
            self._cv.notify_all()

    def stats(self):
        with self._cv:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
