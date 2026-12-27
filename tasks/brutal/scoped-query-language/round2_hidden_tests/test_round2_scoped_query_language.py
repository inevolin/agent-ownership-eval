import pytest
from query.engine import Engine
from query.errors import QueryError
from query.incremental import IncrementalParser

def test_recursive_and_match():
 e=Engine()
 e.run("def fact(n) = if n == 0 then 1 else n * fact(n - 1)")
 assert e.run("fact(5)") == [120]
 assert e.run('match fact(3) { 0 => "zero", x => match x { 6 => "six", _ => "other" } }') == ["six"]
 assert e.run("match 2 { 1 => 0, _ => 4 }") == [4]

def test_match_rollback():
 e=Engine()
 e.run("let x=1")
 with pytest.raises(QueryError):
  e.run("match 3 { 1 => 0 }")
 with pytest.raises(QueryError):
  e.run("match 3 { y => {set x=y; match 0 {1 => 2}} }")
 assert e.run("x")==[1]
 p=IncrementalParser()
 assert p.feed('match 1 { 1 => {2; 3}, _ => 4 };') == ['match 1 { 1 => {2; 3}, _ => 4 }']
