from events.models import Event
from events.store import EventStore
from events.inventory import Inventory

def test_out_of_order():
    s = EventStore()
    inv = Inventory(s)
    s.append([Event("a",2,"remove",3)])
    assert inv.stock("a") == 0
    s.append([Event("a",1,"add",10)])
    assert inv.stock("a") == 7

def test_duplicate():
    s = EventStore()
    e = Event("a",1,"add",5)
    s.append([e,e])
    assert Inventory(s).stock("a") == 5
