from urlnorm.normalize import normalize_url
from urlnorm.links import same_link

def test_normalize():
    assert normalize_url("HTTPS://Example.COM:443/Path?b=2&a=1&utm_source=x") == "https://example.com/Path?a=1&b=2"

def test_repeated():
    assert not same_link("http://example.com/?a=1&a=2", "http://example.com/?a=2")
