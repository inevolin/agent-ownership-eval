import heapq
import threading
import time

from .lease import Lease


class _Request:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count


class Pool:
    def __init__(self, capacity, quotas):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self.quotas = {}
        for tenant, limit in dict(quotas).items():
            if type(limit) is not int or limit <= 0:
                raise ValueError("quota must be a positive integer")
            self.quotas[tenant] = limit
        self._free = list(range(capacity))
        heapq.heapify(self._free)
        self._active = {tenant: 0 for tenant in self.quotas}
        self._waiters = []
        self._closed = False
        self._cond = threading.Condition(threading.Lock())

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if type(count) is not int or count <= 0:
            raise ValueError("count must be a positive integer")
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds tenant quota or pool capacity")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be non-negative")

        req = _Request(tenant, count)
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._cond:
            if self._closed:
                raise RuntimeError("pool is closed")
            self._waiters.append(req)
            granted = False
            try:
                while True:
                    if self._closed:
                        raise RuntimeError("pool is closed")
                    if self._eligible(req):
                        self._waiters.remove(req)
                        connections = [heapq.heappop(self._free) for _ in range(count)]
                        self._active[tenant] += count
                        granted = True
                        return Lease(self, tenant, connections)
                    if timeout == 0:
                        raise TimeoutError("connection request timed out")
                    if deadline is None:
                        self._cond.wait()
                    else:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("connection request timed out")
                        self._cond.wait(remaining)
            finally:
                if not granted and req in self._waiters:
                    self._waiters.remove(req)
                    # A departed waiter may have been the only capacity blocker.
                    self._cond.notify_all()

    def _quota_blocked(self, req):
        return self._active[req.tenant] + req.count > self.quotas[req.tenant]

    def _eligible(self, req):
        for earlier in self._waiters:
            if earlier is req:
                break
            if self._quota_blocked(earlier):
                continue
            return False
        if len(self._free) < req.count:
            return False
        if self._quota_blocked(req):
            return False
        return True

    def _release(self, lease):
        with self._cond:
            if lease.released:
                return
            for conn in lease.connections:
                heapq.heappush(self._free, conn)
            self._active[lease.tenant] -= len(lease.connections)
            lease.released = True
            self._cond.notify_all()

    def set_quota(self, tenant, quota):
        if type(quota) is not int or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cond:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            self._cond.notify_all()

    def close(self):
        with self._cond:
            if self._closed:
                return
            self._closed = True
            self._cond.notify_all()

    def stats(self):
        with self._cond:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
