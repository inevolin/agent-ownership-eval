import threading
import time

from .lease import Lease


class _Waiter:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.connections = None
        self.failed = False


def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class Pool:
    def __init__(self, capacity, quotas):
        if not _positive_int(capacity):
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self.quotas = {}
        for tenant, limit in dict(quotas).items():
            if not _positive_int(limit):
                raise ValueError("quota must be a positive integer")
            self.quotas[tenant] = limit
        self._free = list(range(capacity))
        self._active = {tenant: 0 for tenant in self.quotas}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if (
            not _positive_int(count)
            or count > self.quotas[tenant]
            or count > self.capacity
        ):
            raise ValueError("count must be a positive integer within quota and capacity")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be non-negative")

        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            waiter = _Waiter(tenant, count)
            self._waiters.append(waiter)
            self._dispatch()
            if waiter.connections is None and timeout == 0:
                self._abandon(waiter)
                raise TimeoutError("connection request timed out")
            deadline = None if timeout is None else time.monotonic() + timeout
            while waiter.connections is None and not waiter.failed and timeout != 0:
                if deadline is None:
                    self._cv.wait()
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self._cv.wait(remaining)
            if waiter.connections is None:
                if waiter.failed or self._closed:
                    self._abandon(waiter)
                    raise RuntimeError("pool is closed")
                self._abandon(waiter)
                raise TimeoutError("connection request timed out")
            return Lease(self, tenant, waiter.connections)

    def _abandon(self, waiter):
        try:
            self._waiters.remove(waiter)
        except ValueError:
            return
        if not self._closed:
            self._dispatch()

    def _quota_blocked(self, waiter):
        return self._active[waiter.tenant] + waiter.count > self.quotas[waiter.tenant]

    def _fits(self, waiter):
        return (not self._quota_blocked(waiter)) and len(self._free) >= waiter.count

    def _grant(self, waiter):
        taken = [self._free.pop(0) for _ in range(waiter.count)]
        self._active[waiter.tenant] += waiter.count
        waiter.connections = taken

    def _dispatch(self):
        index = 0
        while index < len(self._waiters):
            waiter = self._waiters[index]
            if self._fits(waiter):
                self._grant(waiter)
                del self._waiters[index]
                continue
            if self._quota_blocked(waiter):
                index += 1
                continue
            break
        self._cv.notify_all()

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
            if not self._closed:
                self._dispatch()
            else:
                self._cv.notify_all()

    def set_quota(self, tenant, quota):
        if not _positive_int(quota):
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            # Publish active usage before the quota so acquire() cannot observe
            # a tenant that has no active counter.
            self._active.setdefault(tenant, 0)
            self.quotas[tenant] = quota
            self._dispatch()

    def close(self):
        with self._cv:
            if self._closed:
                return
            self._closed = True
            for waiter in self._waiters:
                waiter.failed = True
            self._waiters.clear()
            self._cv.notify_all()

    def stats(self):
        with self._cv:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
