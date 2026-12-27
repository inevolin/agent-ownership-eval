from .normalize import normalize_url

def same_link(left, right, strip_params=()):
    return normalize_url(left, strip_params) == normalize_url(right, strip_params)
