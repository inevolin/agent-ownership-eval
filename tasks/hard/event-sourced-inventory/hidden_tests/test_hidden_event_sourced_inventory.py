import json
import pytest
from events.models import Event
from events.store import EventStore
from events.inventory import Inventory

def test_compaction_restore_and_duplicates():
    s = EventStore()
    first = [Event("a",1,"add",3),Event("a",2,"remove",8),Event("a",4,"add",2)]
    s.append(first)
    s.compact("a")
    data = json.loads(json.dumps(s.export()))
    restored = EventStore.restore(data)
    data["streams"].clear()
    restored.append(first)
    restored.append([Event("a",3,"add",4),Event("b",1,"reset",9)])
    inv = Inventory(restored)
    assert inv.stock("a") == 6
    assert inv.stock("b") == 9
    assert inv.pending("a") == 0
    assert Inventory(s).pending("a") == 1
    with pytest.raises(ValueError):
        restored.append([Event("c",1,"add",1),Event("a",1,"add",99)])
    assert inv.stock("c") == 0

def test_conflicting_batch_is_atomic():
    s = EventStore()
    with pytest.raises(ValueError):
        s.append([Event("a",1,"add",1),Event("a",1,"reset",1)])
    s.append([Event("a",1,"reset",0)])
    assert Inventory(s).stock("a") == 0

@pytest.mark.parametrize("args",[
 ("a",0,"add",1),("a",1,"bad",1),("a",1,"add",0),
 ("a",1,"remove",-1),("a",1,"reset",-1),("a",True,"add",1),("a",1,"add",True)
])
def test_invalid_events(args):
    with pytest.raises(ValueError):
        Event(*args)

def test_order_changes_clamping():
    s = EventStore()
    s.append([Event("x",3,"add",2),Event("x",1,"remove",5),Event("x",2,"add",1)])
    assert Inventory(s).stock("x") == 3
    s.compact("unknown")
    assert Inventory(s).pending("unknown") == 0
