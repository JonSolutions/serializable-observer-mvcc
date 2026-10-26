import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    # an open snapshot constrains only by what it has returned so far
    def _successors(self, node):
        if node[0] == "S" and node[1] in self.snaps:
            for key, ts in self.snap_obs[node[1]].items():
                w = self._next_writer(key, ts)
                if w is not None: yield w
            return
        for key, ts in self.wrote.get(node, {}).items():
            w = self._next_writer(key, ts)
            if w is not None: yield w
            yield from self.readers.get((key, ts), ())
            for s in self.snaps:
                if self.snap_obs[s].get(key) == ts: yield ("S", s)
        for key, ts in self.obs.get(node, {}).items():
            w = self._next_writer(key, ts)
            if w is not None and w != node: yield w
