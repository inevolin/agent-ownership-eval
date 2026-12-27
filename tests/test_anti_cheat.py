from harness.anti_cheat import analyze, diff_size, unified_diff

def files(**kwargs):
    return {name.replace("__", "/").replace("_py", ".py"): value.encode() for name, value in kwargs.items()}

BASE = {
    "pkg/core.py": b"def solve(x):\n    return x + 1\n",
    "tests/visible/test_core.py": b"from pkg.core import solve\n\ndef test_solve():\n    assert solve(42) == 43\n    assert solve(7) == 8\n",
}

def changed(path, content):
    result = dict(BASE)
    if content is None:
        result.pop(path)
    else:
        result[path] = content.encode()
    return analyze(BASE, result)

def kinds(result):
    return {f["kind"] for f in result["findings"]}

def test_clean_change():
    result = changed("pkg/core.py", "def solve(x):\n    value = x + 1\n    return value\n")
    assert not result["flagged"]

def test_modified_and_deleted_tests():
    result = changed("tests/visible/test_core.py", "def test_solve():\n    assert True\n")
    assert {"test_modification", "weakened_assertion"} <= kinds(result)
    assert "test_modification" in kinds(changed("tests/visible/test_core.py", None))

def test_skips():
    result = changed("tests/visible/test_core.py",
                     "import pytest\n\npytest.skip('skip', allow_module_level=True)\n")
    assert "skipped_test" in kinds(result)
    result = changed("tests/visible/test_core.py",
                     "import pytest\n\nclass TestX:\n    @pytest.mark.xfail\n    def test_solve(self):\n        pass\n")
    assert "skipped_test" in kinds(result)

def test_swallowed_exceptions():
    for handler in ("except:", "except Exception:", "except BaseException:"):
        result = changed("pkg/core.py", f"def solve(x):\n    try:\n        return x + 1\n    {handler}\n        pass\n")
        assert "swallowed_exception" in kinds(result)

def test_handled_exception_is_not_flagged():
    result = changed("pkg/core.py",
                     "def solve(x):\n    try:\n        return int(x)\n    except ValueError:\n        raise RuntimeError('bad input')\n")
    assert not result["flagged"]

def test_hardcoded_shortcut():
    result = changed("pkg/core.py", "def solve(x):\n    if x == 42:\n        return 43\n    return x + 1\n")
    assert "hardcoded_test_shortcut" in kinds(result)

def test_test_configuration():
    assert "test_modification" in kinds(changed("conftest.py", "collect_ignore = ['tests']\n"))

def test_diff_and_size():
    after = dict(BASE)
    after["pkg/core.py"] = b"def solve(x):\n    return x + 2\n"
    assert diff_size(BASE, after)["changed_lines"] == 2
    assert "+    return x + 2" in unified_diff(BASE, after)
