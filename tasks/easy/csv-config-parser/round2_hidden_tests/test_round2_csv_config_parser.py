import pytest
from configio.loader import load_config

def test_types():
    text = 'key,value\nn,-12\nb,false\nl,"[1, ""x""]"\nother,  z\n'
    assert load_config(text, {"n":"int","b":"bool","l":"list","missing":"int"}) == {
        "n":-12,"b":False,"l":[1,"x"],"other":"  z"}
    assert load_config("key,value\nn,+3\n", {"n":"int"}) == {"n":3}

@pytest.mark.parametrize("kind,value", [
    ("int","1.2"),("int"," 2"),("int",""),("int","١"),("int","1_000"),
    ("bool","True"),("bool","1"),("list","{}"),("list","bad"),("float","1")
])
def test_bad_types(kind,value):
    with pytest.raises(ValueError):
        load_config(f"key,value\nx,{value}\n", {"x":kind})

def test_unknown_missing_type():
    with pytest.raises(ValueError):
        load_config("key,value\n", {"missing":"unknown"})
