import threading
import time

from .lease import Lease


class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("capacity must be a positive integer")
        try:
            items = list(quotas.items())
        except Exception as exc:
            raise ValueError("quotas must be a mapping of tenant to positive integer") from exc
        self.capacity = capacity
        self.quotas = {}
        for tenant, limit in items:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("quota must be a positive integer")
            self.quotas[tenant] = limit
        self._free = list(range(capacity))
        self._active = {tenant: 0 for tenant in self.quotas}
        self._waiters = []
        self._closed = False
        self._cond = threading.Condition()

    def acquire(self, tenant, count=1, timeout=None):
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("count must be a positive integer")
        if count > self.capacity:
            raise ValueError("count exceeds pool capacity")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be a non-negative number or None")
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if count > self.quotas[tenant]:
            raise ValueError("count exceeds tenant quota")

        with self._cond:
            if self._closed:
                raise RuntimeError("pool is closed")
            request = _Request(tenant, count)
            self._waiters.append(request)
            self._grant_ready()
            if request.granted is not None:
                return Lease(self, tenant, request.granted)

            deadline = None if timeout is None else time.monotonic() + timeout
            while request.granted is None and not self._closed:
                if timeout is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self._cond.wait(remaining)
                else:
                    self._cond.wait()

            if request.granted is not None:
                return Lease(self, tenant, request.granted)

            removed = self._dequeue(request)
            if removed:
                self._cond.notify_all()
            if self._closed:
                raise RuntimeError("pool is closed")
            raise TimeoutError("connection request timed out")

    def _quota_blocks(self, request):
        remaining = self.quotas[request.tenant] - self._active[request.tenant]
        return remaining < request.count

    def _grant_ready(self):
        index = 0
        while index < len(self._waiters):
            request = self._waiters[index]
            if self._quota_blocks(request):
                index += 1
                continue
            if len(self._free) < request.count:
                # Blocked only by global capacity: later requests must not pass.
                break
            taken = tuple(self._free.pop(0) for _ in range(request.count))
            self._active[request.tenant] += request.count
            request.granted = taken
            del self._waiters[index]

    def _dequeue(self, request):
        try:
            self._waiters.remove(request)
        except ValueError:
            return False
        self._grant_ready()
        return True

    def _release(self, lease):
        with self._cond:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._free.sort()
            self._active[lease.tenant] -= len(lease.connections)
            self._grant_ready()
            self._cond.notify_all()

    def set_quota(self, tenant, quota):
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("quota must be a positive integer")
        with self._cond:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            # Quota changes can unblock earlier waiters or newly classify them
            # as quota-blocked so later tenants may proceed. Do not cancel
            # waiters whose count now exceeds the quota; they stay queued.
            self._grant_ready()
            self._cond.notify_all()

    def close(self):
        with self._cond:
            if self._closed:
                return
            self._closed = True
            self._waiters.clear()
            self._cond.notify_all()

    def stats(self):
        with self._cond:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }


class _Request:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.granted = None
