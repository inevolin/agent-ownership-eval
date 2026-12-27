from urlnorm.normalize import normalize_url
from urlnorm.links import same_link
from urlnorm.cache import LinkCache

def test_paths():
    cases = {
      "/a/./b/../c":"/a/c",
      "/../../a":"/a",
      "/a/b/..":"/a/",
      "/a/.":"/a/",
      "/a//b/%2e%2e/c":"/a//b/%2e%2e/c",
      "/a/b/":"/a/b/",
    }
    for path, expected in cases.items():
        assert normalize_url("https://example.com" + path) == "https://example.com" + expected

def test_extra_stripping():
    assert normalize_url("https://example.com/?ref=x&Ref=y&utm_a=1&z=2", strip_params=("ref",)) == "https://example.com/?Ref=y&z=2"
    assert same_link("https://example.com/a/../b?ref=1", "https://example.com/b", strip_params=["ref"])
    c = LinkCache()
    c.put("https://example.com/a/../b", 1)
    assert c.get("https://example.com/b") == 1
