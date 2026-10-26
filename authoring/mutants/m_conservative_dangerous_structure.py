import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    # SSI-style: refuse any commit that creates two consecutive rw edges
    # through a concurrent pivot, or first-committer-wins conflicts.
    def commit(self, txn):
        t = self.txns[txn]
        for key in t.writes:
            lst = self.vts.get(key)
            if lst and lst[-1] > t.start:
                self.txns.pop(txn); return False
        start = t.start
        out_rw = any(self._next_writer(k, ts) is not None for k, ts in t.obs.items())
        in_rw = any(self.readers.get((k, self.vts[k][-1] if k in self.vts else 0))
                    for k in t.writes) or any(
                    self._visible_ts(k, s) == (self.vts[k][-1] if k in self.vts else 0)
                    for k in t.writes for s in self.snaps.values())
        if out_rw and in_rw:
            self.txns.pop(txn); return False
        return super().commit(txn)
