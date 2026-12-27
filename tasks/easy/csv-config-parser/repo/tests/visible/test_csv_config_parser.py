from configio.loader import load_config

def test_quoted_comma():
    assert load_config('key,value\nhost,"a,b"\n') == {"host": "a,b"}

def test_plain():
    assert load_config("key,value\nport,8080\n") == {"port": "8080"}
