import pytest
from urlnorm.normalize import normalize_url
from urlnorm.cache import LinkCache

@pytest.mark.parametrize("source,expected", [
 ("http://EXAMPLE.com:80", "http://example.com/"),
 ("https://example.com:80/A/", "https://example.com:80/A/"),
 ("http://[::1]:8080/X#Frag", "http://[::1]:8080/X#Frag"),
 ("https://example.com?z=&a=2&a=1&UTM_x=3", "https://example.com/?UTM_x=3&a=2&a=1&z="),
 ("https://example.com/?q=a+b&x=%2f~", "https://example.com/?q=a%20b&x=%2F~"),
 ("https://example.com/?utm_a=1#", "https://example.com/#"),
 ("https://example.com/?flag", "https://example.com/?flag="),
])
def test_cases(source, expected):
    assert normalize_url(source) == expected
    assert normalize_url(expected) == expected

@pytest.mark.parametrize("url", ["/relative", "ftp://example.com/a", "https:///missing", "http://user@example.com/", "http://example.com:bad/", "http://example.com:99999/"])
def test_invalid(url):
    with pytest.raises(ValueError):
        normalize_url(url)

def test_cache():
    c = LinkCache()
    c.put("http://EXAMPLE.com:80/?b=2&a=1", 7)
    assert c.get("http://example.com/?a=1&b=2&utm_medium=mail") == 7
    assert c.get("http://example.com/other", "missing") == "missing"
