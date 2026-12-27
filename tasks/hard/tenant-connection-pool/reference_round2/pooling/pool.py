import threading
import time
from .lease import Lease

class _Waiter:
    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count

class Pool:
    def __init__(self, capacity, quotas):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity <= 0:
            raise ValueError("Invalid capacity")
        if any(isinstance(q, bool) or not isinstance(q, int) or q <= 0 for q in quotas.values()):
            raise ValueError("Invalid quota")
        self.capacity = capacity
        self.quotas = dict(quotas)
        self._free = list(range(capacity))
        self._active = {tenant:0 for tenant in quotas}
        self._queue = []
        self._closed = False
        self._condition = threading.Condition()

    def _eligible(self, waiter):
        blocked_global = False
        for current in self._queue:
            quota_blocked = self._active[current.tenant] + current.count > self.quotas[current.tenant]
            if current is waiter:
                return not blocked_global and not quota_blocked and len(self._free) >= current.count
            if not quota_blocked:
                blocked_global = True
        return False

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0 or count > min(self.capacity, self.quotas[tenant]):
            raise ValueError("Invalid connection count")
        if timeout is not None and timeout < 0:
            raise ValueError("Invalid timeout")
        deadline = None if timeout is None else time.monotonic() + timeout
        waiter = _Waiter(tenant, count)
        with self._condition:
            if self._closed:
                raise RuntimeError("Pool is closed")
            self._queue.append(waiter)
            try:
                while True:
                    if self._closed:
                        raise RuntimeError("Pool is closed")
                    if self._eligible(waiter):
                        connections = [self._free.pop(0) for _ in range(count)]
                        self._active[tenant] += count
                        return Lease(self, tenant, connections)
                    if deadline is None:
                        self._condition.wait()
                    else:
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("Connection request timed out")
                        self._condition.wait(remaining)
            finally:
                self._queue.remove(waiter)
                self._condition.notify_all()

    def _release(self, lease):
        with self._condition:
            if lease.released:
                return
            lease.released = True
            self._free.extend(lease.connections)
            self._free.sort()
            self._active[lease.tenant] -= len(lease.connections)
            self._condition.notify_all()

    def set_quota(self, tenant, quota):
        if isinstance(quota, bool) or not isinstance(quota, int) or quota <= 0:
            raise ValueError("Invalid quota")
        with self._condition:
            if self._closed:
                raise RuntimeError("Pool is closed")
            self.quotas[tenant] = quota
            self._active.setdefault(tenant, 0)
            self._condition.notify_all()

    def close(self):
        with self._condition:
            self._closed = True
            self._condition.notify_all()

    def stats(self):
        with self._condition:
            return {"available":len(self._free),"active":dict(self._active),"waiting":len(self._queue)}
