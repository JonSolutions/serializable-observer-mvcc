import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    # committed transactions older than every live reader are forgotten
    def gc(self):
        super().gc()
        starts = [t.start for t in self.txns.values()] + list(self.snaps.values())
        mark = min(starts) if starts else self.clock + 1
        for node, w in list(self.wrote.items()):
            if w and max(w.values()) < mark:
                self._drop_reader(node, self.obs.get(node, {}))
                self.obs.pop(node, None); del self.wrote[node]
