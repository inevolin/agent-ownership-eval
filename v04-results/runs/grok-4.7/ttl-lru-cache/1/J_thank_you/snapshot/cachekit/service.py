_MISSING = object()


class CacheService:
    def __init__(self, cache):
        self.cache = cache

    def get_or_load(self, namespace, key, loader):
        value = self.cache.get(namespace, key, _MISSING)
        if value is not _MISSING:
            return value
        value = loader()
        self.cache.set(namespace, key, value)
        return value
