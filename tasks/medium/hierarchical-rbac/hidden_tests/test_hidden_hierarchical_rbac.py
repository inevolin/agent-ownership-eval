from access.policy import Policy
from access.directory import Directory
import pytest

def test_diamond_and_late_definition():
    p = Policy()
    p.add_role("a", parents=["b","c"])
    p.add_role("b", parents=["d"])
    p.add_role("c", parents=["d"])
    p.assign("u","a")
    assert not p.check("u","read","x")
    p.add_role("d", allow=["*:*"])
    assert p.check("u","write","anything")
    p.add_role("block", deny=["write:secret/*"])
    p.assign("u","block")
    assert not p.check("u","write","secret/a/b")
    assert p.check("u","write","secretary/a")
    assert not p.check("other","read","x")

def test_wildcards_and_boundaries():
    p = Policy()
    p.add_role("r", allow=["*:public", "read:docs/*"])
    p.assign("u","r")
    assert p.check("u","delete","public")
    assert p.check("u","read","docs/a/b")
    assert not p.check("u","read","docs")
    assert not p.check("u","read","docs-old/a")
    assert not p.check("u","write","docs/a")
    assert Directory(p).filter("u","read",["public","none","docs/z","public"]) == ["public","docs/z","public"]

def test_duplicate_and_deep_chain():
    p = Policy()
    for i in range(1200):
        p.add_role(str(i), parents=[str(i+1)])
    p.add_role("1200", allow=["read:end"])
    p.assign("u","0")
    assert p.check("u","read","end")
    with pytest.raises(ValueError):
        p.add_role("0")
