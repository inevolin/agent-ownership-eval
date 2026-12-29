import threading
from .lease import Lease

class Pool:
    def __init__(self, capacity, quotas):
        self.capacity = capacity
        self.quotas = dict(quotas)
        self._free = list(range(capacity))
        self._active = {tenant:0 for tenant in quotas}
        self._lock = threading.Lock()

    def acquire(self, tenant, count=1, timeout=None):
        if tenant not in self.quotas:
            raise KeyError(tenant)
        taken = []
        with self._lock:
            for _ in range(count):
                if not self._free or self._active[tenant] >= self.quotas[tenant]:
                    raise TimeoutError("Connection request timed out")
                taken.append(self._free.pop(0))
                self._active[tenant] += 1
        return Lease(self, tenant, taken)

    def _release(self, lease):
        with self._lock:
            self._free.extend(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
            lease.released = True

    def close(self):
        pass

    def stats(self):
        with self._lock:
            return {"available":len(self._free),"active":dict(self._active),"waiting":0}
