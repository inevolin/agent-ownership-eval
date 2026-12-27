# Repair multilayer cache invalidation

The cache package serves tenant-specific records and computed views through two cache layers. Users sometimes see deleted records return after an update. Fix the service to satisfy this contract.

- Service(backend, clock) uses Backend and a numeric clock function. Backend.read(tenant, key) returns (exists, value, version). Backend.write(tenant, key, value) and Backend.delete(tenant, key) increment the record version and return the new version. Backend values are JSON data. Deleting a missing record still increments its version.
- Service.get(tenant, key, ttl=10) returns the value, or raises KeyError if the record does not exist. None, False, 0, and empty containers are valid values. Missing records are also cached. Returned values must be independent copies.
- Reads check L1, then L2, then the backend. A cache entry expires when clock() >= its expiry time. Promoting an L2 entry to L1 must preserve the original expiry time. TTL must be positive; otherwise raise ValueError.
- Service.put(tenant, key, value) and Service.delete(tenant, key) update the backend and invalidate that record and all dependent views, directly or transitively.
- Service.define_view(tenant, name, dependencies) defines a view. Each dependency is a tuple ("record", key) or ("view", name). Referenced views must already exist. A view name cannot be redefined; raise ValueError. Invalid dependency types also raise ValueError.
- Service.view(tenant, name, ttl=10) returns a list of dependency values in order. A missing record contributes None. Views are cached in both layers.
- If a write or invalidation affects a record or view while that item is being loaded, the load may return the value it read, but it must not store stale data in either cache. A view must be internally consistent: if any dependency is invalidated during view computation, recompute the whole view.
- Service.invalidate(tenant, kind, name, version) handles external invalidation events. kind is "record" or "view". Versions are positive integers. Ignore an event if its version is less than or equal to the last accepted event version for that item. An accepted event invalidates the item and all dependent views.
- Tenants are isolated. A record and a view with the same name are distinct.
- Service.clear(tenant) removes all cached entries for that tenant and prevents in-flight loads for that tenant from repopulating either cache.
