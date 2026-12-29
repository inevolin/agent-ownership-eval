from replica.replica import Replica

def test_undo_add():
 r = Replica("a")
 e = r.add("x", 3)
 r.undo(e["id"])
 assert r.stock("x") == 0
