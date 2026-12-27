from urllib.parse import urlsplit, parse_qsl, quote

def _remove_dot_segments(path):
    if not path:
        return "/"
    segments = path.split("/")
    output = []
    for i, segment in enumerate(segments[1:], start=1):
        last = i == len(segments) - 1
        if segment in (".", ".."):
            if segment == ".." and output:
                output.pop()
            if last:
                output.append("")
        else:
            output.append(segment)
    return "/" + "/".join(output)

def normalize_url(url, strip_params=()):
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
    pairs = [(k, v) for k, v in pairs if not k.startswith("utm_") and k not in strip_params]
    pairs.sort(key=lambda pair: pair[0])
    query = "&".join(quote(k, safe="") + "=" + quote(v, safe="") for k, v in pairs)
    result = scheme + "://" + host + _remove_dot_segments(parts.path)
    if query:
        result += "?" + query
    if "#" in url:
        result += "#" + parts.fragment
    return result
