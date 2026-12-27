from query.engine import Engine

def test_precedence():
    e = Engine()
    assert e.run("2 ** 3 ** 2; -2 ** 2") == [512, -4]

def test_short_circuit():
    assert Engine().run("false and missing; true or missing") == [False, True]
