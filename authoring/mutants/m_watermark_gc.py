import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    def gc(self):
        starts = [t.start for t in self.txns.values()] + list(self.snaps.values())
        mark = min(starts) if starts else self.clock + 1
        for key, versions in self.payload.items():
            below = [ts for ts in versions if ts < mark]
            for ts in below[:-1]:
                del versions[ts]
