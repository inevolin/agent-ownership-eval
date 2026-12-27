import json
import pytest
from events.models import Event
from events.store import EventStore
from events.inventory import Inventory

def test_corrections_and_history():
    s = EventStore()
    s.append([
        Event("a",1,"add",5),
        Event("a",2,"remove",8),
        Event("a",3,"add",2),
        Event("a",4,"correct",10,target=1),
    ])
    inv = Inventory(s)
    assert [inv.stock_at("a",i) for i in range(5)] == [0,5,0,2,4]
    s.compact("a")
    s = EventStore.restore(json.loads(json.dumps(s.export())))
    inv = Inventory(s)
    s.append([Event("a",5,"correct",1,target=3)])
    assert inv.stock("a") == 3
    assert inv.stock_at("a",4) == 4
    s.append([Event("a",5,"correct",1,target=3)])

def test_invalid_correction_atomic():
    s = EventStore()
    s.append([Event("a",1,"add",5),Event("a",3,"correct",0,target=1)])
    before = s.export()
    with pytest.raises(ValueError):
        s.append([Event("a",2,"add",1),Event("b",1,"add",2)])
    assert s.export() == before
    with pytest.raises(ValueError):
        Inventory(s).stock_at("a",2)

def test_correction_cannot_target_correction():
    s = EventStore()
    s.append([Event("a",1,"reset",2),Event("a",2,"correct",3,target=1)])
    with pytest.raises(ValueError):
        s.append([Event("a",3,"correct",4,target=2)])
    assert Inventory(s).stock("a") == 3
