# Fix fair multi-tenant connection pooling

Fix the multi-tenant connection pool.

- Pool(capacity, quotas) creates capacity connections numbered 0 through capacity - 1. quotas maps tenant names to positive integer limits. capacity must be a positive integer. Unknown tenants raise KeyError.
- Pool.acquire(tenant, count=1, timeout=None) atomically acquires count distinct connections and returns a Lease. count must be a positive integer no greater than the tenant quota and capacity; otherwise raise ValueError immediately.
- A tenant may hold at most its quota of connections. Total leased connections must not exceed capacity.
- Waiting requests are considered in global FIFO order. A request may pass earlier waiting requests only if every skipped request belongs to a tenant that cannot currently satisfy that earlier request because of its tenant quota. A request blocked only by global capacity must not be bypassed by a later request. If an earlier request is blocked by its tenant quota, a later request from another tenant may proceed if it fits.
- timeout=None waits indefinitely; timeout=0 tries once. If the timeout expires, raise TimeoutError and remove the request from the queue. Negative timeouts raise ValueError.
- Lease.release() returns all its connections. Releasing the same lease more than once has no effect. Leases support context managers and release on exit, including exceptions.
- Pool.close() prevents new acquisitions with RuntimeError and wakes all waiting requests, which also raise RuntimeError. Existing leases can still be released. Closing twice is harmless.
- Pool.stats() returns a consistent dict with "available", "active" (mapping tenant to active connection count), and "waiting" (number of waiting requests).
- Session.run(tenant, count, callback, timeout=None) acquires a lease, calls callback with the lease's connection tuple, and always releases the lease.
