import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    # closing a snapshot freezes its whole view as observations
    def close_snapshot(self, snap):
        start = self.snaps.pop(snap); self.snap_obs.pop(snap)
        obs = {k: self._visible_ts(k, start) for k in self.vts}
        node = ("S", snap); self.obs[node] = obs; self._add_reader(node, obs)
