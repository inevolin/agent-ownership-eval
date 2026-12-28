import threading
import time

from .lease import Lease


class Pool:
    def __init__(self, capacity, quotas):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        cleaned = {}
        for tenant, limit in dict(quotas).items():
            if type(limit) is not int or limit <= 0:
                raise ValueError("quota must be a positive integer")
            cleaned[tenant] = limit
        self.capacity = capacity
        self.quotas = cleaned
        self._free = list(range(capacity))
        self._active = {tenant: 0 for tenant in cleaned}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        if timeout is not None and timeout < 0:
            raise ValueError("timeout must be non-negative")
        if type(count) is not int or count <= 0:
            raise ValueError("count must be a positive integer")
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds tenant quota or capacity")

        deadline = None if timeout is None else time.monotonic() + timeout
        waiter = {"tenant": tenant, "count": count}
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self._waiters.append(waiter)
            granted = None
            try:
                while True:
                    if self._closed:
                        raise RuntimeError("pool is closed")
                    if self._can_grant(waiter):
                        granted = [self._free.pop(0) for _ in range(count)]
                        self._active[tenant] += count
                        break
                    if deadline is not None and time.monotonic() >= deadline:
                        raise TimeoutError("connection request timed out")
                    remaining = None if deadline is None else deadline - time.monotonic()
                    if remaining is not None and remaining <= 0:
                        raise TimeoutError("connection request timed out")
                    self._cv.wait(remaining)
            finally:
                self._waiters.remove(waiter)
                self._cv.notify_all()
            return Lease(self, tenant, granted)

    def _quota_blocked(self, waiter):
        tenant = waiter["tenant"]
        return self._active[tenant] + waiter["count"] > self.quotas[tenant]

    def _can_grant(self, waiter):
        for earlier in self._waiters:
            if earlier is waiter:
                break
            # Skip only requests that cannot be satisfied due to tenant quota.
            # A request blocked solely by global capacity must not be bypassed.
            if not self._quota_blocked(earlier):
                return False
        if self._quota_blocked(waiter):
            return False
        return len(self._free) >= waiter["count"]

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            self._free.extend(lease.connections)
            self._free.sort()
            self._active[lease.tenant] -= len(lease.connections)
            lease.released = True
            self._cv.notify_all()

    def set_quota(self, tenant, quota):
        if type(quota) is not int or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            # Recheck waiters: a lowered quota may now be skippable, and a
            # raised quota may unblock an earlier request.
            self._cv.notify_all()

    def close(self):
        with self._cv:
            if self._closed:
                return
            self._closed = True
            self._cv.notify_all()

    def stats(self):
        with self._cv:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
