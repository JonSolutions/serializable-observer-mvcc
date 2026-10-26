import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    # collected versions disappear from the chain entirely
    def gc(self):
        super().gc()
        for key, versions in self.payload.items():
            keep = [i for i, ts in enumerate(self.vts[key]) if ts in versions]
            self.vts[key] = [self.vts[key][i] for i in keep]
            self.vwriter[key] = [self.vwriter[key][i] for i in keep]
