import heapq
import threading
from .lease import Lease


def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class _Request:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.event = threading.Event()
        self.connections = None
        self.error = None


class Pool:
    def __init__(self, capacity, quotas):
        if not _positive_int(capacity):
            raise ValueError("capacity must be a positive integer")
        quotas = dict(quotas)
        for limit in quotas.values():
            if not _positive_int(limit):
                raise ValueError("quotas must be positive integers")
        self.capacity = capacity
        self.quotas = quotas
        self._free = list(range(capacity))
        heapq.heapify(self._free)
        self._active = {tenant: 0 for tenant in quotas}
        self._waiters = []
        self._lock = threading.Lock()
        self._closed = False

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if not _positive_int(count) or count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count must be a positive integer no greater than the tenant quota and capacity")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be a non-negative number or None")

        request = _Request(tenant, count)
        with self._lock:
            if self._closed:
                raise RuntimeError("pool is closed")
            self._waiters.append(request)
            self._grant_fair()
            if request.connections is None and request.error is None and timeout == 0:
                self._waiters.remove(request)
                self._grant_fair()
                raise TimeoutError("connection request timed out")

        if request.connections is None and request.error is None:
            signaled = request.event.wait() if timeout is None else request.event.wait(timeout)
            if not signaled:
                with self._lock:
                    if request.connections is None and request.error is None:
                        try:
                            self._waiters.remove(request)
                        except ValueError:
                            pass
                        self._grant_fair()
                        raise TimeoutError("connection request timed out")

        if request.error is not None:
            raise request.error
        return Lease(self, tenant, request.connections)

    def _blocked_by(self, request):
        remaining = self.quotas[request.tenant] - self._active[request.tenant]
        if remaining < request.count:
            return "quota"
        if len(self._free) < request.count:
            return "capacity"
        return None

    def _grant_fair(self):
        granted = []
        for request in self._waiters:
            reason = self._blocked_by(request)
            if reason == "capacity":
                break
            if reason == "quota":
                continue
            conns = tuple(heapq.heappop(self._free) for _ in range(request.count))
            self._active[request.tenant] += request.count
            request.connections = conns
            granted.append(request)
        for request in granted:
            self._waiters.remove(request)
            request.event.set()

    def _release(self, lease):
        with self._lock:
            if lease.released:
                return
            lease.released = True
            for conn in lease.connections:
                heapq.heappush(self._free, conn)
            self._active[lease.tenant] -= len(lease.connections)
            if not self._closed:
                self._grant_fair()

    def set_quota(self, tenant, quota):
        if not _positive_int(quota):
            raise ValueError("quota must be a positive integer")
        with self._lock:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            self._grant_fair()

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            pending = list(self._waiters)
            self._waiters.clear()
            for request in pending:
                request.error = RuntimeError("pool is closed")
                request.event.set()

    def stats(self):
        with self._lock:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
