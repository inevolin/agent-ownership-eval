from replica.replica import Replica

def test_reset_transfer():
 a=Replica("a")
 a.add("x",5)
 a.transfer("x","y",2)
 a.reset("x",0)
 assert a.stock("x")==0
 assert a.stock("y")==2
