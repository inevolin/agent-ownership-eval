from urllib.parse import urlsplit, urlencode, parse_qsl

def normalize_url(url):
    parts = urlsplit(url.lower())
    query = dict(parse_qsl(parts.query))
    return parts.scheme + "://" + parts.netloc + parts.path + ("?" + urlencode(query) if query else "")
