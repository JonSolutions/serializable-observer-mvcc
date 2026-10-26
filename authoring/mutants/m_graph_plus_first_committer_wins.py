import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    def commit(self, txn):
        t = self.txns[txn]
        for key in t.writes:
            lst = self.vts.get(key)
            if lst and lst[-1] > t.start:
                self.txns.pop(txn); return False
        return super().commit(txn)
