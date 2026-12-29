import threading
import time
from collections import deque

from .lease import Lease


class _Waiter:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self.quotas = dict(quotas)
        self._free = deque(range(capacity))
        self._active = {tenant: 0 for tenant in self.quotas}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if (
            isinstance(count, bool)
            or not isinstance(count, int)
            or count <= 0
            or count > self.quotas[tenant]
            or count > self.capacity
        ):
            raise ValueError("count must be a positive integer no greater than the tenant quota and capacity")
        if timeout is not None and (
            isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout < 0
        ):
            raise ValueError("timeout must be non-negative or None")

        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            waiter = _Waiter(tenant, count)
            self._waiters.append(waiter)
            try:
                deadline = None if timeout is None else time.monotonic() + timeout
                while True:
                    if self._closed:
                        raise RuntimeError("pool is closed")
                    if self._eligible(waiter):
                        connections = [self._free.popleft() for _ in range(count)]
                        self._active[tenant] += count
                        self._waiters.remove(waiter)
                        waiter = None
                        self._cv.notify_all()
                        return Lease(self, tenant, connections)
                    if timeout == 0 or (deadline is not None and time.monotonic() >= deadline):
                        raise TimeoutError("connection request timed out")
                    remaining = None if deadline is None else deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("connection request timed out")
                    self._cv.wait(remaining)
            finally:
                if waiter is not None and waiter in self._waiters:
                    self._waiters.remove(waiter)
                    self._cv.notify_all()

    def _eligible(self, waiter):
        for earlier in self._waiters:
            if earlier is waiter:
                break
            # Skip an earlier waiter only when its own tenant quota cannot satisfy it.
            # A waiter blocked solely by global capacity must not be bypassed.
            if self._active[earlier.tenant] + earlier.count <= self.quotas[earlier.tenant]:
                return False
        return (
            len(self._free) >= waiter.count
            and self._active[waiter.tenant] + waiter.count <= self.quotas[waiter.tenant]
        )

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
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
