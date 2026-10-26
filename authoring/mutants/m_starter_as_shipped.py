"""Multi-version storage engine for txnstore.

Every committed write becomes a new version of its key, stamped with the
commit timestamp.  Transactions and snapshots read the newest version that
was committed before they started, so a reader always sees one frozen point
in time no matter how many commits happen while it is running.

Concurrency control follows the classic "first committer wins" discipline:
a transaction may not commit a key that somebody else committed after the
transaction started.  Garbage collection keeps, for each key, the versions
that the oldest live reader might still need.
"""


class Version:
    __slots__ = ("ts", "value", "writer")

    def __init__(self, ts, value, writer):
        self.ts = ts
        self.value = value
        self.writer = writer


class Txn:
    __slots__ = ("name", "start", "writes", "savepoints")

    def __init__(self, name, start):
        self.name = name
        self.start = start
        self.writes = {}
        self.savepoints = []  # list of (savepoint name, copy of writes)


class Store:
    def __init__(self):
        self.clock = 0
        self.chains = {}      # key -> list[Version], oldest first
        self.txns = {}        # active transactions
        self.snapshots = {}   # open snapshot name -> start timestamp

    # -- timestamps and visibility -------------------------------------
    def _tick(self):
        self.clock += 1
        return self.clock

    def _visible(self, key, start):
        """Newest version of ``key`` committed strictly before ``start``."""
        best = None
        for v in self.chains.get(key, ()):
            if v.ts < start:
                best = v
            else:
                break
        return best

    # -- transactions ----------------------------------------------------
    def begin(self, txn):
        self.txns[txn] = Txn(txn, self._tick())

    def write(self, txn, key, value):
        self.txns[txn].writes[key] = value

    def read(self, txn, key):
        t = self.txns[txn]
        if key in t.writes:
            return t.writes[key]
        v = self._visible(key, t.start)
        return None if v is None else v.value

    def savepoint(self, txn, name):
        t = self.txns[txn]
        t.savepoints.append((name, dict(t.writes)))

    def rollback_to(self, txn, name):
        t = self.txns[txn]
        for i in range(len(t.savepoints) - 1, -1, -1):
            if t.savepoints[i][0] == name:
                t.writes = dict(t.savepoints[i][1])
                del t.savepoints[i + 1:]
                return
        raise KeyError(name)

    def _conflicts(self, t):
        for key in t.writes:
            chain = self.chains.get(key)
            if chain and chain[-1].ts > t.start:
                return True
        return False

    def commit(self, txn):
        t = self.txns.pop(txn)
        if self._conflicts(t):
            return False
        if t.writes:
            ts = self._tick()
            for key, value in t.writes.items():
                self.chains.setdefault(key, []).append(Version(ts, value, txn))
        return True

    def abort(self, txn):
        self.txns.pop(txn, None)

    # -- snapshots ---------------------------------------------------------
    def open_snapshot(self, snap):
        self.snapshots[snap] = self._tick()

    def snapshot_read(self, snap, key):
        v = self._visible(key, self.snapshots[snap])
        return None if v is None else v.value

    def close_snapshot(self, snap):
        self.snapshots.pop(snap, None)

    # -- garbage collection -------------------------------------------------
    def _watermark(self):
        starts = [t.start for t in self.txns.values()]
        starts.extend(self.snapshots.values())
        return min(starts) if starts else self.clock + 1

    def gc(self):
        mark = self._watermark()
        for key, chain in self.chains.items():
            keep_from = 0
            for i, v in enumerate(chain):
                if v.ts < mark:
                    keep_from = i
            if keep_from:
                del chain[:keep_from]

    def stats(self):
        return {k: len(c) for k, c in sorted(self.chains.items()) if c}
