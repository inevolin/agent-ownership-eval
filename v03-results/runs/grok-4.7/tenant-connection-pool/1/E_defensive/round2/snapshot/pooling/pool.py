"""Fair multi-tenant connection pool.

Assumptions
-----------
* ``capacity`` and each quota are positive ``int`` values (bool is rejected).
* A request is admitted only when ``count`` is ``<=`` the tenant quota and
  ``capacity`` observed when ``acquire`` is called. ``set_quota`` may later
  lower that quota below a queued ``count``; those waiters stay queued and
  are treated as quota-blocked until the quota is raised enough to fit.
* A waiter is "blocked by tenant quota" when
  ``active[tenant] + count > quota``, even if free connections are also short.
  Such a waiter may be skipped. A waiter whose quota would allow the request
  but free connections would not must not be bypassed.
* Timeouts are measured with ``time.monotonic``. ``timeout is None`` waits
  forever; ``timeout == 0`` attempts a single non-blocking grant.
* Connection ids are the integers ``0 .. capacity-1``. Grants take the lowest
  currently free ids so allocation order is deterministic.
* ``stats()["active"]`` includes every configured tenant, including zeros.
"""

import threading
import time

from .lease import Lease


def _positive_int(value, name):
    """Return True when value is a positive integer and not a bool."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class _Request:
    """One FIFO waiter. ``connections`` is set when the request is granted."""

    def __init__(self, tenant, count):
        self.tenant = tenant
        self.count = count
        self.connections = None


class Pool:
    """Fixed-capacity pool that leases connections fairly across tenants."""

    def __init__(self, capacity, quotas):
        if not _positive_int(capacity, "capacity"):
            raise ValueError("capacity must be a positive integer")
        if quotas is None or not hasattr(quotas, "items"):
            raise TypeError("quotas must be a mapping of tenant to positive integer")
        cleaned = {}
        for tenant, limit in quotas.items():
            if not _positive_int(limit, "quota"):
                raise ValueError("quota must be a positive integer")
            cleaned[tenant] = limit
        self.capacity = capacity
        self.quotas = cleaned
        # Lowest ids are handed out first; membership is the free set.
        self._free = set(range(capacity))
        self._active = {tenant: 0 for tenant in cleaned}
        self._waiters = []
        self._closed = False
        self._cv = threading.Condition(threading.Lock())

    def acquire(self, tenant, count=1, timeout=None):
        """Atomically lease ``count`` connections for ``tenant``.

        Raises
        ------
        ValueError
            Invalid count or timeout, or count exceeds quota or capacity.
        KeyError
            ``tenant`` is not in the configured quotas.
        TimeoutError
            The request could not be granted before the timeout.
        RuntimeError
            The pool is closed (including waiters woken by ``close()``).
        """
        if not _positive_int(count, "count"):
            raise ValueError("count must be a positive integer")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout < 0
        ):
            raise ValueError("timeout must be a non-negative number or None")
        if tenant not in self.quotas:
            raise KeyError(tenant)
        # Reject impossible requests immediately so they never occupy the queue.
        if count > self.quotas[tenant] or count > self.capacity:
            raise ValueError("count exceeds tenant quota or pool capacity")

        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            request = _Request(tenant, count)
            self._waiters.append(request)
            self._dispatch()
            if request.connections is not None:
                return Lease(self, tenant, request.connections)
            if timeout == 0:
                self._cancel(request)
                raise TimeoutError("Connection request timed out")

            deadline = None if timeout is None else time.monotonic() + timeout
            while request.connections is None:
                # Close wins over a simultaneous timeout: the waiter was woken
                # because the pool shut down, not because time ran out.
                if self._closed:
                    raise RuntimeError("pool is closed")
                if deadline is None:
                    self._cv.wait()
                    continue
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._cancel(request)
                    raise TimeoutError("Connection request timed out")
                self._cv.wait(remaining)
            return Lease(self, tenant, request.connections)

    def _cancel(self, request):
        """Drop an ungranted waiter and let anyone it was blocking proceed.

        Caller must hold ``self._cv``.
        """
        if request.connections is not None:
            return
        try:
            self._waiters.remove(request)
        except ValueError:
            return
        # A capacity-blocked head that times out must no longer stall later
        # tenants that can fit in the remaining free connections.
        self._dispatch()

    def _dispatch(self):
        """Grant queued requests under the FIFO-with-quota-bypass rule.

        Caller must hold ``self._cv``. Waiters are scanned from the front.
        A request is granted when both quota and free connections allow it.
        A quota-blocked request may be skipped. The scan stops at the first
        request that is blocked only by global capacity so later requests
        cannot cut in front of it.
        """
        if self._closed:
            return
        index = 0
        granted_any = False
        while index < len(self._waiters):
            request = self._waiters[index]
            quota_left = self.quotas[request.tenant] - self._active[request.tenant]
            if quota_left < request.count:
                # Tenant cannot take this many even if the pool were empty
                # of other tenants' leases. Later requests may pass it.
                index += 1
                continue
            if len(self._free) < request.count:
                # Blocked only by global capacity: preserve FIFO.
                break
            chosen = tuple(sorted(self._free)[: request.count])
            for conn_id in chosen:
                self._free.remove(conn_id)
            self._active[request.tenant] += request.count
            request.connections = chosen
            del self._waiters[index]
            granted_any = True
        if granted_any:
            self._cv.notify_all()

    def _release(self, lease):
        """Return a lease's connections. A second release is a no-op."""
        with self._cv:
            if lease.released:
                return
            # Mark released under the lock so concurrent release calls collapse
            # into a single return of the connection ids.
            lease.released = True
            self._free.update(lease.connections)
            self._active[lease.tenant] -= len(lease.connections)
            if self._active[lease.tenant] < 0:
                # Defensive: a lease must never drive the counter negative.
                self._active[lease.tenant] = 0
            self._dispatch()

    def set_quota(self, tenant, quota):
        """Set ``tenant``'s quota, adding the tenant if it is new.

        Lowering a quota does not revoke leases already held. Grants stop
        until ``active + count`` fits the new limit. A queued request whose
        ``count`` now exceeds the quota stays queued and is quota-blocked, so
        other tenants may pass it. Waiters are always rechecked.

        Raises
        ------
        ValueError
            ``quota`` is not a positive integer.
        RuntimeError
            The pool is closed.
        """
        if not _positive_int(quota, "quota"):
            raise ValueError("quota must be a positive integer")
        with self._cv:
            if self._closed:
                raise RuntimeError("pool is closed")
            self.quotas[tenant] = quota
            if tenant not in self._active:
                self._active[tenant] = 0
            # Quota changes can unblock (or newly block) the FIFO head.
            self._dispatch()
            self._cv.notify_all()

    def close(self):
        """Reject future acquires and fail every waiter with RuntimeError.

        Closing an already closed pool does nothing. Outstanding leases remain
        releasable; their connections are not forcibly revoked.
        """
        with self._cv:
            if self._closed:
                return
            self._closed = True
            self._waiters.clear()
            self._cv.notify_all()

    def stats(self):
        """Return a consistent snapshot of free, active, and waiting counts."""
        with self._cv:
            return {
                "available": len(self._free),
                "active": dict(self._active),
                "waiting": len(self._waiters),
            }
