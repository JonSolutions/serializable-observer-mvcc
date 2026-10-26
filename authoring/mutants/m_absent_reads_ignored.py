import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    def read(self, txn, key):
        t = self.txns[txn]
        if key in t.writes: return t.writes[key]
        ts = self._visible_ts(key, t.start)
        if ts: t.obs.setdefault(key, ts); return self.payload[key][ts]
        return None
    def snapshot_read(self, snap, key):
        ts = self._visible_ts(key, self.snaps[snap])
        if ts: self.snap_obs[snap].setdefault(key, ts); return self.payload[key][ts]
        return None
    def _successors(self, node):
        if node[0] == "S" and node[1] in self.snaps:
            start = self.snaps[node[1]]
            for key in self.vts:
                v = self._visible_ts(key, start)
                if v:
                    w = self._next_writer(key, v)
                    if w is not None: yield w
            for key, ts in self.wrote.get(node, {}).items(): pass
            return
        yield from super()._successors(node)
