import threading
import time
from collections import deque

from .lease import Lease


class _Waiter:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.granted = False
        self.connections = None


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        try:
            quotas = dict(quotas)
        except Exception as exc:
            raise ValueError("quotas must map tenants to positive integer limits") from exc
        normalized = {}
        for tenant, limit in quotas.items():
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("quotas must map tenants to positive integer limits")
            normalized[tenant] = limit
        self.capacity = capacity
        self.quotas = normalized
        self._free = deque(range(capacity))
        self._active = {tenant: 0 for tenant in normalized}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition(threading.Lock())

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("count must be a positive integer")
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds tenant quota or pool capacity")
        if timeout is not None and (
            isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout < 0
        ):
            raise ValueError("timeout must be a non-negative number or None")

        deadline = None if timeout is None else time.monotonic() + timeout
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            waiter = _Waiter(tenant, count)
            self._waiters.append(waiter)
            try:
                while not waiter.granted:
                    if self._closed:
                        raise RuntimeError("pool is closed")
                    self._grant_fair()
                    if waiter.granted:
                        break
                    if timeout == 0:
                        raise TimeoutError("connection request timed out")
                    if timeout is None:
                        self._cv.wait()
                        continue
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("connection request timed out")
                    self._cv.wait(remaining)
            except BaseException:
                if not waiter.granted:
                    try:
                        self._waiters.remove(waiter)
                    except ValueError:
                        pass
                    if not self._closed:
                        self._grant_fair()
                raise
            return Lease(self, tenant, waiter.connections)

    def _grant_fair(self):
        """Grant queued requests in FIFO order.

        A later request may pass an earlier one only when that earlier request
        cannot be satisfied because of its tenant quota. A request blocked by
        global capacity stops the scan so nothing behind it can bypass it.
        """
        if self._closed:
            return
        index = 0
        granted_any = False
        while index < len(self._waiters):
            waiter = self._waiters[index]
            quota_left = self.quotas[waiter.tenant] - self._active[waiter.tenant]
            if quota_left < waiter.count:
                index += 1
                continue
            if len(self._free) < waiter.count:
                break
            taken = [self._free.popleft() for _ in range(waiter.count)]
            self._active[waiter.tenant] += waiter.count
            waiter.connections = taken
            waiter.granted = True
            del self._waiters[index]
            granted_any = True
        if granted_any:
            self._cv.notify_all()

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
            if not self._closed:
                self._grant_fair()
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
            # Recheck waiters against the new limit. Over-quota requests stay
            # queued and are treated as tenant-quota blocked by _grant_fair.
            self._grant_fair()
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
