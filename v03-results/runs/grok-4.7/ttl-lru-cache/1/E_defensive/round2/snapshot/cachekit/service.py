"""Load-through helper for Cache. Distinguishes a cache miss from stored falsy values."""

_MISSING = object()


class CacheService:
    """Read-through facade. Does not cache a value if ``loader`` raises."""

    def __init__(self, cache):
        if cache is None:
            raise ValueError("cache is required")
        self.cache = cache

    def get_or_load(self, namespace, key, loader, ttl=None):
        """Return the cached value, or call ``loader``, store it, and return it.

        ``None``, ``0``, ``False``, and ``""`` are valid cached values and must
        not trigger another load. If ``loader`` raises, the exception propagates
        and nothing is stored. ``ttl`` is forwarded to ``set`` only when loading.
        """
        if not callable(loader):
            raise ValueError("loader must be callable")
        # Reject a bad override before the loader runs or the cache is touched.
        self.cache._resolve_ttl(ttl)
        value = self.cache.get(namespace, key, _MISSING)
        if value is not _MISSING:
            return value
        loaded = loader()
        self.cache.set(namespace, key, loaded, ttl=ttl)
        return loaded
