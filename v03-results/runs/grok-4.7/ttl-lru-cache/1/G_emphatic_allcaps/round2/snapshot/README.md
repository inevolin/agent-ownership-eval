# Fix cache expiry, eviction, and namespaces

Fix the cache package. Cache(capacity, ttl, clock) stores values under (namespace, key).

- capacity must be a positive integer and ttl a positive number; otherwise raise ValueError.
- An entry expires when clock() >= stored_time + ttl. set() replaces the value and resets its TTL, making it most recently used.
- get(namespace, key, default=None) returns the stored value and marks a live entry as most recently used. Missing or expired entries return default. None is a valid stored value.
- Before inserting or replacing an entry, remove all expired entries. If a new entry would exceed capacity, evict the least recently used live entry.
- invalidate(namespace) removes entries in that namespace and its descendants. Namespaces are slash-separated paths. Invalidating "users" removes "users" and "users/1", but not "users2". Return the number of live entries removed.
- len(cache) returns the number of live entries.
- CacheService.get_or_load(namespace, key, loader) returns a cached value if present; otherwise it calls loader(), stores the result, and returns it. If loader raises, propagate the error and store nothing.
