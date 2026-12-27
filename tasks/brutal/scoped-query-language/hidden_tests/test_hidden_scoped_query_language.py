import pytest
from query.engine import Engine
from query.errors import QueryError
from query.incremental import IncrementalParser

def test_lexical_closures():
 e=Engine()
 r=e.run("""
 let x = 10;
 let f = fn(y) -> x + y;
 let g = fn(x) -> f(1);
 g(100);
 let make = fn(n) -> fn() -> { set n = n + 1; n };
 let c = make(0);
 c(); c()
 """)
 assert r[3] == 11
 assert r[-2:] == [1,2]

def test_precedence_and_calls():
 e=Engine()
 assert e.run("2 ** -2; -2 ** 2 ** 2; (fn(x)->x*2)(3); [1,2,3][1]; 8 / 2 / 2") == [0.25,-16,6,2,2]
 assert e.run("if false then 1 else if true then 2 else 3") == [2]

@pytest.mark.parametrize("text",["1 < 2 < 3","[1,]","true + 1","1 / 0","fn(a,a)->a"])
def test_invalid(text):
 with pytest.raises(QueryError):
  Engine().run(text)

def test_rollback():
 e=Engine()
 e.run("let x=1; let f=fn()->{set x=x+1; x}")
 with pytest.raises(QueryError):
  e.run("let y={set x=5; f(); 1/0}")
 assert e.run("x; f()") == [1,2]
 with pytest.raises(QueryError):
  e.run("y")

def test_incremental():
 text='let a="x;\\\"y"; # comment ; "\n {a; [1,2]}; 3'
 p=IncrementalParser()
 out=[]
 for c in text:
  out.extend(p.feed(c))
 out.extend(p.finish())
 assert len(out)==3
 e=Engine()
 assert [e.run(s)[0] for s in out] == ['x;"y',[1,2],3]
 p=IncrementalParser()
 p.feed("[1,2")
 with pytest.raises(QueryError):
  p.finish()
