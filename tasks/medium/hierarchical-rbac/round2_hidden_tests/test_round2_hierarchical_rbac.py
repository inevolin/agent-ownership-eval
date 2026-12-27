from access.policy import Policy
from access.directory import Directory

def test_revoke_remove_suspend():
    p = Policy()
    p.add_role("base", allow=["read:x"], deny=["read:y"])
    p.add_role("child", parents=["base"], allow=["write:x"])
    p.assign("u","child")
    d = Directory(p)
    assert d.explain("u","read","x") == "allow"
    assert d.explain("u","read","y") == "deny"
    assert d.explain("u","read","z") == "default_deny"
    p.suspend("u")
    assert not d.can("u","read","x")
    assert d.explain("u","read","z") == "deny"
    assert d.filter("u","read",["x"]) == []
    p.restore("u")
    p.remove_role("base")
    assert not p.check("u","read","x")
    assert p.check("u","write","x")
    p.add_role("base", allow=["read:z"])
    assert p.check("u","read","z")
    p.revoke("u","child")
    assert not p.check("u","write","x")
    p.revoke("nobody","none")
    p.remove_role("none")
    p.restore("nobody")
