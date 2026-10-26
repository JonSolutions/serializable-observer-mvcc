import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _base import ref


class Store(ref.Store):
    def savepoint(self, txn, name):
        t = self.txns[txn]; t.savepoints.append((name, dict(t.writes), dict(t.obs)))
    def rollback_to(self, txn, name):
        t = self.txns[txn]
        for i in range(len(t.savepoints) - 1, -1, -1):
            if t.savepoints[i][0] == name:
                t.writes = dict(t.savepoints[i][1]); t.obs = dict(t.savepoints[i][2])
                del t.savepoints[i + 1:]; return
