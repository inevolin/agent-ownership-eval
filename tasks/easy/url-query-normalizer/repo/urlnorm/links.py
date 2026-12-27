from .normalize import normalize_url

def same_link(left, right):
    return normalize_url(left) == normalize_url(right)
