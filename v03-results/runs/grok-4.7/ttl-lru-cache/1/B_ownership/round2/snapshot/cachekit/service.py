from .cache import _validate_ttl

_MISSING = object()


class CacheService:
    def __init__(self, cache):
        self.cache = cache

    def get_or_load(self, namespace, key, loader, ttl=None):
        value = self.cache.get(namespace, key, _MISSING)
        if value is _MISSING:
            if ttl is not None:
                # Reject invalid overrides before calling the loader so a bad
                # ttl cannot observe or persist a loaded value.
                _validate_ttl(ttl)
            value = loader()
            self.cache.set(namespace, key, value, ttl)
        return value
