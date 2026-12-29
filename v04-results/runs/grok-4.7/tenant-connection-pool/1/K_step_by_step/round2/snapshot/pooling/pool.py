import threading
import time

from .lease import Lease


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        parsed = {}
        for tenant, limit in dict(quotas).items():
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("quotas must map tenants to positive integer limits")
            parsed[tenant] = limit
        self.capacity = capacity
        self.quotas = parsed
        self._free = list(range(capacity))
        self._active = {tenant: 0 for tenant in parsed}
        self._waiters = []
        self._closed = False
        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("count must be a positive integer")
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds tenant quota or pool capacity")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be non-negative or None")

        deadline = None if timeout is None else time.monotonic() + timeout
        waiter = _Waiter(tenant, count)
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self._waiters.append(waiter)
            self._grant_waiters()
            while waiter.connections is None:
                if self._closed:
                    self._remove_waiter(waiter)
                    raise RuntimeError("pool is closed")
                if timeout == 0:
                    break
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    break
                self._cv.wait(None if remaining is None else remaining)
            if waiter.connections is None:
                self._remove_waiter(waiter)
                if not self._closed:
                    self._grant_waiters()
                if self._closed:
                    raise RuntimeError("pool is closed")
                raise TimeoutError("Connection request timed out")
            return Lease(self, tenant, waiter.connections)

    def _grant_waiters(self):
        if self._closed:
            return
        idx = 0
        while idx < len(self._waiters):
            waiter = self._waiters[idx]
            quota_blocked = (
                self._active[waiter.tenant] + waiter.count > self.quotas[waiter.tenant]
            )
            if quota_blocked:
                idx += 1
                continue
            if len(self._free) < waiter.count:
                break
            granted = tuple(self._free.pop(0) for _ in range(waiter.count))
            self._active[waiter.tenant] += waiter.count
            waiter.connections = granted
            del self._waiters[idx]
        self._cv.notify_all()

    def _remove_waiter(self, waiter):
        try:
            self._waiters.remove(waiter)
        except ValueError:
            pass

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
            if self._closed:
                self._cv.notify_all()
                return
            self._grant_waiters()

    def set_quota(self, tenant, quota):
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            if tenant not in self._active:
                self._active[tenant] = 0
            self.quotas[tenant] = quota
            # Lowered quotas do not cancel waiters; grant logic treats
            # requests that no longer fit as tenant-quota blocked.
            self._grant_waiters()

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


class _Waiter:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.connections = None
