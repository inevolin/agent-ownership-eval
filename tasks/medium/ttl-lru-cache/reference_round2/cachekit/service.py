from .cache import MISSING

class CacheService:
    def __init__(self, cache):
        self.cache = cache

    def get_or_load(self, namespace, key, loader, ttl=None):
        value = self.cache.get(namespace, key, MISSING)
        if value is MISSING:
            value = loader()
            self.cache.set(namespace, key, value, ttl=ttl)
        return value
