from urllib.parse import urlsplit, parse_qsl, quote

def normalize_url(url):
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("Expected an absolute HTTP or HTTPS URL")
    if parts.username is not None or parts.password is not None:
        raise ValueError("User information is not allowed")
    host = parts.hostname.lower()
    if ":" in host:
        host = "[" + host + "]"
    port = parts.port
    if port is not None and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        host += ":" + str(port)
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    pairs = [(k, v) for k, v in pairs if not k.startswith("utm_")]
    pairs.sort(key=lambda pair: pair[0])
    query = "&".join(quote(k, safe="") + "=" + quote(v, safe="") for k, v in pairs)
    result = scheme + "://" + host + (parts.path or "/")
    if query:
        result += "?" + query
    if "#" in url:
        result += "#" + parts.fragment
    return result
