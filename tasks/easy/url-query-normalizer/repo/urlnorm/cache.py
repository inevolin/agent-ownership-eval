from .normalize import normalize_url

class LinkCache:
    def __init__(self):
        self._data = {}

    def put(self, url, value):
        self._data[normalize_url(url)] = value

    def get(self, url, default=None):
        return self._data.get(normalize_url(url), default)
