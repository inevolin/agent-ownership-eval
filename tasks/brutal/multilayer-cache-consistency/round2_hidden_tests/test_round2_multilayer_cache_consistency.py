import pytest
from cache.backend import Backend
from cache.service import Service

def test_redefine_and_remove():
 b=Backend()
 s=Service(b,lambda:0)
 s.put("t","a",1)
 s.put("t","b",2)
 s.define_view("t","v",[("record","a")])
 s.define_view("t","top",[("view","v")])
 assert s.view("t","top")==[[1]]
 s.redefine_view("t","v",[("record","b")])
 assert s.view("t","top")==[[2]]
 s.put("t","b",3)
 assert s.view("t","top")==[[3]]
 with pytest.raises(ValueError):
  s.redefine_view("t","v",[("view","top")])
 assert s.view("t","v")==[3]
 with pytest.raises(ValueError):
  s.remove_view("t","v")
 s.remove_view("t","top")
 with pytest.raises(KeyError):
  s.view("t","top")
 s.define_view("t","top",[("record","a")])
 assert s.view("t","top")==[1]
 with pytest.raises(KeyError):
  s.redefine_view("t","none",[])

def test_redefine_during_load():
 b=Backend()
 s=Service(b,lambda:0)
 s.put("t","a",1)
 s.put("t","b",2)
 s.define_view("t","v",[("record","a")])
 b.hook=lambda:s.redefine_view("t","v",[("record","b")])
 assert s.view("t","v")==[2]
 assert s.view("t","v")==[2]
