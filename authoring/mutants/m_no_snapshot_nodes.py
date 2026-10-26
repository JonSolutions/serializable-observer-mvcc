import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    # snapshots are passive views, never part of the conflict graph
    def _successors(self, node):
        for n in super()._successors(node):
            if n[0] != "S":
                yield n
    def close_snapshot(self, snap):
        del self.snaps[snap]; self.snap_obs.pop(snap)
