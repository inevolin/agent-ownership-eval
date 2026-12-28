_MISSING = object()


class CacheService:
    def __init__(self, cache):
        self.cache = cache

    def get_or_load(self, namespace, key, loader, ttl=None):
        value = self.cache.get(namespace, key, _MISSING)
        if value is _MISSING:
            # Reject an invalid override before calling the loader so a failure
            # neither stores a value nor runs a load with a doomed ttl.
            self.cache._resolve_ttl(ttl)
            value = loader()
            self.cache.set(namespace, key, value, ttl)
        return value
