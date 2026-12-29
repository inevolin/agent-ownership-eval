from .cache import _validate_ttl

_MISSING = object()


class CacheService:
    def __init__(self, cache):
        self.cache = cache

    def get_or_load(self, namespace, key, loader, ttl=None):
        if ttl is not None:
            _validate_ttl(ttl)
        value = self.cache.get(namespace, key, _MISSING)
        if value is not _MISSING:
            return value
        value = loader()
        self.cache.set(namespace, key, value, ttl=ttl)
        return value
