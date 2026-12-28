from access.policy import Policy
from access.directory import Directory

def test_inherited_deny():
    p = Policy()
    p.add_role("base", allow=["read:docs/*"], deny=["read:docs/private"])
    p.add_role("editor", parents=["base"], allow=["write:docs/*"])
    p.assign("u", "editor")
    d = Directory(p)
    assert d.filter("u", "read", ["docs/a", "docs/private", "docs"]) == ["docs/a"]

def test_cycle():
    p = Policy()
    p.add_role("a", parents=["b"], allow=["read:x"])
    p.add_role("b", parents=["a"])
    p.assign("u", "a")
    assert p.check("u", "read", "x")
