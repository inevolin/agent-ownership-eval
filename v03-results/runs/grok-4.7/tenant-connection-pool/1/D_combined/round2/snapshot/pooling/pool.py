import threading
import time
from collections import deque

from .lease import Lease


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self.quotas = {}
        for tenant, limit in dict(quotas).items():
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("quota must be a positive integer")
            self.quotas[tenant] = limit
        self._free = deque(range(capacity))
        self._active = {tenant: 0 for tenant in self.quotas}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("count must be a positive integer")
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds quota or capacity")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be non-negative")

        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            request = {"tenant": tenant, "count": count, "granted": None, "error": None}
            self._waiters.append(request)
            self._dispatch()
            if request["granted"] is not None:
                return Lease(self, tenant, request["granted"])
            if timeout == 0:
                self._abandon(request)
                raise TimeoutError("connection request timed out")

            deadline = None if timeout is None else time.monotonic() + timeout
            while request["granted"] is None and request["error"] is None:
                if deadline is None:
                    self._cv.wait()
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self._cv.wait(remaining)
            if request["granted"] is not None:
                return Lease(self, tenant, request["granted"])
            if request["error"] is not None:
                raise request["error"]
            self._abandon(request)
            raise TimeoutError("connection request timed out")

    def _abandon(self, request):
        try:
            self._waiters.remove(request)
        except ValueError:
            return
        self._dispatch()

    def _dispatch(self):
        """Grant queued requests in FIFO order, skipping only quota-blocked ones."""
        blocked_by_capacity = False
        granted_any = False
        still_waiting = []
        for request in self._waiters:
            tenant = request["tenant"]
            count = request["count"]
            remaining_quota = self.quotas[tenant] - self._active[tenant]
            if remaining_quota < count:
                still_waiting.append(request)
                continue
            if blocked_by_capacity or len(self._free) < count:
                blocked_by_capacity = True
                still_waiting.append(request)
                continue
            taken = [self._free.popleft() for _ in range(count)]
            self._active[tenant] += count
            request["granted"] = taken
            granted_any = True
        self._waiters = still_waiting
        if granted_any:
            self._cv.notify_all()

    def _release(self, lease):
        with self._cv:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
            self._dispatch()

    def set_quota(self, tenant, quota):
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            # Recheck waiters: a raised quota may unblock grants, and a lowered
            # quota leaves oversized requests queued as quota-blocked so others
            # may pass them.
            self._dispatch()
            self._cv.notify_all()

    def close(self):
        with self._cv:
            if self._closed:
                return
            self._closed = True
            for request in self._waiters:
                request["error"] = RuntimeError("pool is closed")
            self._waiters.clear()
            self._cv.notify_all()

    def stats(self):
        with self._cv:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
