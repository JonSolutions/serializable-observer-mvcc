"""Write one engine file per plausible low-effort abstraction."""
import pathlib
HDR = ("import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent))\n"
       "from _base import ref\n\n")
M = {}
M["no_snapshot_nodes"] = """
class Store(ref.Store):
    # snapshots are passive views, never part of the conflict graph
    def _successors(self, node):
        for n in super()._successors(node):
            if n[0] != "S":
                yield n
    def close_snapshot(self, snap):
        del self.snaps[snap]; self.snap_obs.pop(snap)
"""
M["snapshot_actual_reads_only"] = """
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
"""
M["snapshot_view_kept_after_close"] = """
class Store(ref.Store):
    # closing a snapshot freezes its whole view as observations
    def close_snapshot(self, snap):
        start = self.snaps.pop(snap); self.snap_obs.pop(snap)
        obs = {k: self._visible_ts(k, start) for k in self.vts}
        node = ("S", snap); self.obs[node] = obs; self._add_reader(node, obs)
"""
M["absent_reads_ignored"] = """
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
"""
M["rollback_discards_reads"] = """
class Store(ref.Store):
    def savepoint(self, txn, name):
        t = self.txns[txn]; t.savepoints.append((name, dict(t.writes), dict(t.obs)))
    def rollback_to(self, txn, name):
        t = self.txns[txn]
        for i in range(len(t.savepoints) - 1, -1, -1):
            if t.savepoints[i][0] == name:
                t.writes = dict(t.savepoints[i][1]); t.obs = dict(t.savepoints[i][2])
                del t.savepoints[i + 1:]; return
"""
M["graph_plus_first_committer_wins"] = """
class Store(ref.Store):
    def commit(self, txn):
        t = self.txns[txn]
        for key in t.writes:
            lst = self.vts.get(key)
            if lst and lst[-1] > t.start:
                self.txns.pop(txn); return False
        return super().commit(txn)
"""
M["conservative_dangerous_structure"] = """
class Store(ref.Store):
    # SSI-style: refuse any commit that creates two consecutive rw edges
    # through a concurrent pivot, or first-committer-wins conflicts.
    def commit(self, txn):
        t = self.txns[txn]
        for key in t.writes:
            lst = self.vts.get(key)
            if lst and lst[-1] > t.start:
                self.txns.pop(txn); return False
        start = t.start
        out_rw = any(self._next_writer(k, ts) is not None for k, ts in t.obs.items())
        in_rw = any(self.readers.get((k, self.vts[k][-1] if k in self.vts else 0))
                    for k in t.writes) or any(
                    self._visible_ts(k, s) == (self.vts[k][-1] if k in self.vts else 0)
                    for k in t.writes for s in self.snaps.values())
        if out_rw and in_rw:
            self.txns.pop(txn); return False
        return super().commit(txn)
"""
M["watermark_gc"] = """
class Store(ref.Store):
    def gc(self):
        starts = [t.start for t in self.txns.values()] + list(self.snaps.values())
        mark = min(starts) if starts else self.clock + 1
        for key, versions in self.payload.items():
            below = [ts for ts in versions if ts < mark]
            for ts in below[:-1]:
                del versions[ts]
"""
M["gc_drops_version_metadata"] = """
class Store(ref.Store):
    # collected versions disappear from the chain entirely
    def gc(self):
        super().gc()
        for key, versions in self.payload.items():
            keep = [i for i, ts in enumerate(self.vts[key]) if ts in versions]
            self.vts[key] = [self.vts[key][i] for i in keep]
            self.vwriter[key] = [self.vwriter[key][i] for i in keep]
"""
M["gc_prunes_old_transactions"] = """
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
        for node in [n for n in self.obs if n not in self.wrote and n[0] == "T"]:
            self._drop_reader(node, self.obs[node]); del self.obs[node]
"""
for name, body in M.items():
    pathlib.Path(__file__).with_name(f"m_{name}.py").write_text(HDR + body)
print(len(M), "mutants")
