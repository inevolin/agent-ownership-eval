_MISSING = object()


def _valid_ttl(ttl):
    return not isinstance(ttl, bool) and isinstance(ttl, (int, float)) and ttl > 0


class CacheService:
    def __init__(self, cache):
        self.cache = cache

    def get_or_load(self, namespace, key, loader, ttl=None):
        value = self.cache.get(namespace, key, _MISSING)
        if value is not _MISSING:
            return value
        if ttl is not None and not _valid_ttl(ttl):
            raise ValueError("ttl must be a positive number")
        value = loader()
        self.cache.set(namespace, key, value, ttl=ttl)
        return value
