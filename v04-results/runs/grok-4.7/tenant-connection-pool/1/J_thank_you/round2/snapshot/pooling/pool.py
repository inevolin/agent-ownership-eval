import threading
import time
from collections import deque

from .lease import Lease


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        normalized = {}
        for tenant, limit in dict(quotas).items():
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("quotas must map tenants to positive integers")
            normalized[tenant] = limit
        self.capacity = capacity
        self.quotas = normalized
        self._free = deque(range(capacity))
        self._active = {tenant: 0 for tenant in normalized}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        self._validate_timeout(timeout)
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

        request = _Request(tenant, count)
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self._waiters.append(request)
            deadline = None if timeout is None else time.monotonic() + timeout
            try:
                while request.granted is None:
                    if self._closed:
                        raise RuntimeError("pool is closed")
                    self._grant_ready()
                    if request.granted is not None:
                        break
                    if timeout is not None:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("Connection request timed out")
                        self._cv.wait(remaining)
                    else:
                        self._cv.wait()
            except BaseException:
                if request.granted is None:
                    try:
                        self._waiters.remove(request)
                    except ValueError:
                        pass
                    else:
                        # A removed waiter may have been the capacity blocker.
                        self._grant_ready()
                raise
            return Lease(self, tenant, request.granted)

    def _grant_ready(self):
        if self._closed:
            return
        granted_any = False
        index = 0
        while index < len(self._waiters):
            request = self._waiters[index]
            quota_left = self.quotas[request.tenant] - self._active[request.tenant]
            if quota_left < request.count:
                # Earlier request cannot proceed because of its tenant quota.
                # A later request may pass it.
                index += 1
                continue
            if len(self._free) < request.count:
                # Blocked only by global capacity: nobody behind may bypass.
                break
            taken = [self._free.popleft() for _ in range(request.count)]
            self._active[request.tenant] += request.count
            request.granted = taken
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
            self._grant_ready()

    def set_quota(self, tenant, quota):
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            # Register the tenant before publishing the quota so concurrent
            # acquire calls never observe a quota without an active counter.
            if tenant not in self._active:
                self._active[tenant] = 0
            self.quotas[tenant] = quota
            # Lowered quotas do not cancel waiters whose count no longer fits;
            # _grant_ready treats them as quota-blocked and may serve others.
            self._grant_ready()
            self._cv.notify_all()

    def close(self):
        with self._cv:
            self._closed = True
            self._cv.notify_all()

    def stats(self):
        with self._cv:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }

    @staticmethod
    def _validate_timeout(timeout):
        if timeout is None:
            return
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout < 0:
            raise ValueError("timeout must be a non-negative number or None")


class _Request:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.granted = None
