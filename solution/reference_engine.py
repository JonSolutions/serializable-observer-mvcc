"""Multi-version storage engine for txnstore (serializable reference).

Design
------
* Payloads (the values of committed versions) live in ``self.payload`` and are
  the only thing garbage collection reclaims.
* Version *metadata* -- for every key, the ordered list of commit timestamps
  and the writer of each -- is kept for the life of the store, because the
  conflict structure between committed transactions is defined in terms of
  "which version came next", and that must not depend on whether the payload
  of an intermediate version was collected.
* Every committed transaction and every snapshot is a node of the
  multiversion serialization graph (version order = commit order):
      wr  W -> R   R observed the version W wrote
      ww  W -> W'  W' wrote the next version after W's
      rw  R -> W'  R observed a version whose successor W' wrote
  An open snapshot observes its whole view (every key); a closed snapshot
  keeps only the observations it actually returned.  Reads of a key with no
  visible version observe the "absent" pseudo-version 0.
* A commit is accepted iff adding the transaction keeps the graph acyclic,
  which (Bernstein/Goodman) is exactly the existence of an equivalent serial
  order that respects commit order on every key.  Because the graph was
  acyclic before, it is enough to look for a path from the new node back to
  itself.  Edges are derived on demand from the metadata, so they survive any
  amount of payload collection.
"""
from bisect import bisect_left, bisect_right

ABSENT = 0


class _Txn:
    __slots__ = ("start", "writes", "savepoints", "obs")

    def __init__(self, start):
        self.start = start
        self.writes = {}
        self.savepoints = []
        self.obs = {}          # key -> observed version ts (0 = absent)


class Store:
    def __init__(self):
        self.clock = 0
        self.vts = {}          # key -> [commit ts ...] ascending (metadata)
        self.vwriter = {}      # key -> [writer node ...] parallel to vts
        self.payload = {}      # key -> {ts: value}   (reclaimable)
        self.txns = {}         # active transactions
        self.snaps = {}        # open snapshot -> start ts
        self.snap_obs = {}     # open snapshot -> {key: ts} actually returned
        self.obs = {}          # committed/closed node -> {key: ts}
        self.wrote = {}        # committed node -> {key: ts}
        self.readers = {}      # (key, ts) -> set of committed/closed nodes

    # -- helpers -------------------------------------------------------------
    def _tick(self):
        self.clock += 1
        return self.clock

    def _visible_ts(self, key, start):
        lst = self.vts.get(key)
        if not lst:
            return ABSENT
        i = bisect_left(lst, start) - 1
        return lst[i] if i >= 0 else ABSENT

    def _next_writer(self, key, ts):
        lst = self.vts.get(key)
        if not lst:
            return None
        i = bisect_right(lst, ts)
        return self.vwriter[key][i] if i < len(lst) else None

    def _successors(self, node):
        if node[0] == "S" and node[1] in self.snaps:
            start = self.snaps[node[1]]
            for key in self.vts:
                w = self._next_writer(key, self._visible_ts(key, start))
                if w is not None:
                    yield w
        else:
            for key, ts in self.obs.get(node, {}).items():
                w = self._next_writer(key, ts)
                if w is not None and w != node:
                    yield w
        for key, ts in self.wrote.get(node, {}).items():
            w = self._next_writer(key, ts)
            if w is not None:
                yield w
            yield from self.readers.get((key, ts), ())
            for s, start in self.snaps.items():
                if self._visible_ts(key, start) == ts:
                    yield ("S", s)

    def _on_cycle(self, node):
        seen = {node}
        stack = [iter(self._successors(node))]
        while stack:
            nxt = next(stack[-1], None)
            if nxt is None:
                stack.pop()
                continue
            if nxt == node:
                return True
            if nxt not in seen:
                seen.add(nxt)
                stack.append(iter(self._successors(nxt)))
        return False

    def _add_reader(self, node, obs):
        for key, ts in obs.items():
            self.readers.setdefault((key, ts), set()).add(node)

    def _drop_reader(self, node, obs):
        for key, ts in obs.items():
            s = self.readers.get((key, ts))
            if s is not None:
                s.discard(node)
                if not s:
                    del self.readers[(key, ts)]

    # -- transactions ------------------------------------------------------
    def begin(self, txn):
        self.txns[txn] = _Txn(self._tick())

    def write(self, txn, key, value):
        self.txns[txn].writes[key] = value

    def read(self, txn, key):
        t = self.txns[txn]
        if key in t.writes:
            return t.writes[key]
        ts = self._visible_ts(key, t.start)
        t.obs.setdefault(key, ts)
        return self.payload[key][ts] if ts else None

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

    def commit(self, txn):
        t = self.txns.pop(txn)
        node = ("T", txn)
        ts = self.clock + 1
        for key in t.writes:
            self.vts.setdefault(key, []).append(ts)
            self.vwriter.setdefault(key, []).append(node)
        self.obs[node] = t.obs
        self.wrote[node] = {k: ts for k in t.writes}
        self._add_reader(node, t.obs)
        if self._on_cycle(node):
            for key in t.writes:
                self.vts[key].pop()
                self.vwriter[key].pop()
                if not self.vts[key]:
                    del self.vts[key], self.vwriter[key]
            self._drop_reader(node, t.obs)
            del self.obs[node], self.wrote[node]
            return False
        self.clock = ts
        for key, value in t.writes.items():
            self.payload.setdefault(key, {})[ts] = value
        if not t.obs and not t.writes:
            del self.obs[node], self.wrote[node]
        return True

    def abort(self, txn):
        self.txns.pop(txn, None)

    # -- snapshots ---------------------------------------------------------
    def open_snapshot(self, snap):
        self.snaps[snap] = self._tick()
        self.snap_obs[snap] = {}

    def snapshot_read(self, snap, key):
        ts = self._visible_ts(key, self.snaps[snap])
        self.snap_obs[snap].setdefault(key, ts)
        return self.payload[key][ts] if ts else None

    def close_snapshot(self, snap):
        del self.snaps[snap]
        obs = self.snap_obs.pop(snap)
        if obs:
            node = ("S", snap)
            self.obs[node] = obs
            self._add_reader(node, obs)

    # -- garbage collection ---------------------------------------------------
    def gc(self):
        starts = [t.start for t in self.txns.values()] + list(self.snaps.values())
        for key, versions in self.payload.items():
            keep = {self.vts[key][-1]}
            for s in starts:
                ts = self._visible_ts(key, s)
                if ts:
                    keep.add(ts)
            for ts in [x for x in versions if x not in keep]:
                del versions[ts]

    def stats(self):
        return {k: len(v) for k, v in sorted(self.payload.items()) if v}
