"""Authoring-only independent oracles for txnstore scripts.

Neither oracle shares code with the reference engine.  Both keep every
version forever and recompute everything from the contract's definitions.

* ``mode="search"``: at each commit, look for an explicit serial order of all
  participants (committed transactions, snapshots, the committing
  transaction) by backtracking.  Exponential; used on small scripts.
* ``mode="rebuild"``: at each commit, rebuild the complete multiversion
  serialization graph from scratch as an explicit edge list and test it
  with Kahn's algorithm.  Polynomial; used on large scripts.
"""
import json
import sys


def run(ops, mode="search"):
    clock = 0
    versions = {}            # key -> list of (ts, writer, value)
    active = {}              # txn -> dict(start, writes, sps, obs)
    snaps = {}               # snap -> dict(start, obs, open)
    committed = []           # list of dict(id, obs, writes{key:ts})
    retained = {}            # key -> set(ts) payloads kept
    out = []

    def vis(key, start):
        best = (0, None, None)
        for v in versions.get(key, []):
            if v[0] < start:
                best = v
        return best

    def participants(cand):
        keys = set(versions) | set(cand["writes"])
        nodes = [dict(id=c["id"], obs=c["obs"], writes=c["writes"]) for c in committed]
        for name, s in snaps.items():
            if s["open"]:
                obs = {k: vis(k, s["start"])[0] for k in keys}
            else:
                obs = dict(s["obs"])
            if obs:
                nodes.append(dict(id=("S", name), obs=obs, writes={}))
        nodes.append(cand)
        return nodes

    def writer_order(nodes):
        order = {}
        for n in nodes:
            for k, ts in n["writes"].items():
                order.setdefault(k, []).append((ts, n["id"]))
        for k in order:
            order[k].sort()
        return order

    def ok_search(nodes):
        order = writer_order(nodes)
        by_ts = {k: {ts: w for ts, w in lst} for k, lst in order.items()}
        n = len(nodes)
        placed = []
        used = [False] * n
        last = {}            # key -> writer id most recently placed
        count = {}           # key -> number of writers of key placed

        def can_place(node):
            for k, ts in node["writes"].items():
                idx = [t for t, _ in order[k]].index(ts)
                if count.get(k, 0) != idx:
                    return False
            for k, ts in node["obs"].items():
                want = None if ts == 0 else by_ts.get(k, {}).get(ts)
                if ts != 0 and want is None:
                    return False
                if last.get(k) != want:
                    return False
            return True

        def rec():
            if len(placed) == n:
                return True
            for i in range(n):
                if not used[i] and can_place(nodes[i]):
                    node = nodes[i]
                    saved = {k: last.get(k) for k in node["writes"]}
                    used[i] = True
                    placed.append(i)
                    for k in node["writes"]:
                        last[k] = node["id"]
                        count[k] = count.get(k, 0) + 1
                    if rec():
                        return True
                    for k in node["writes"]:
                        count[k] -= 1
                        if saved[k] is None:
                            last.pop(k, None)
                        else:
                            last[k] = saved[k]
                    placed.pop()
                    used[i] = False
            return False

        return rec()

    def ok_rebuild(nodes):
        order = writer_order(nodes)
        ids = [x["id"] for x in nodes]
        edges = {i: set() for i in ids}
        for k, lst in order.items():
            for a, b in zip(lst, lst[1:]):
                edges[a[1]].add(b[1])                      # ww
        for r in nodes:
            for k, ts in r["obs"].items():
                lst = order.get(k, [])
                if ts:
                    w = [wid for t, wid in lst if t == ts][0]
                    if w != r["id"]:
                        edges[w].add(r["id"])              # wr
                later = [wid for t, wid in lst if t > ts and wid != r["id"]]
                if later:
                    edges[r["id"]].add(later[0])           # rw
        indeg = {i: 0 for i in ids}
        for a in ids:
            for b in edges[a]:
                if a != b:
                    indeg[b] += 1
        q = [i for i in ids if indeg[i] == 0]
        seen = 0
        while q:
            a = q.pop()
            seen += 1
            for b in edges[a]:
                if a != b:
                    indeg[b] -= 1
                    if indeg[b] == 0:
                        q.append(b)
        return seen == len(ids)

    check = ok_search if mode == "search" else ok_rebuild

    for op in ops:
        kind = op["op"]
        if kind == "begin":
            clock += 1
            active[op["txn"]] = dict(start=clock, writes={}, sps=[], obs={})
        elif kind == "write":
            active[op["txn"]]["writes"][op["key"]] = op["value"]
        elif kind == "read" and "txn" in op:
            t = active[op["txn"]]
            k = op["key"]
            if k in t["writes"]:
                out.append(t["writes"][k])
            else:
                ts, _, val = vis(k, t["start"])
                if k not in t["obs"]:
                    t["obs"][k] = ts
                out.append(val)
        elif kind == "read":
            s = snaps[op["snap"]]
            ts, _, val = vis(op["key"], s["start"])
            s["obs"].setdefault(op["key"], ts)
            out.append(val)
        elif kind == "savepoint":
            t = active[op["txn"]]
            t["sps"].append((op["name"], dict(t["writes"])))
        elif kind == "rollback_to":
            t = active[op["txn"]]
            i = max(j for j, (nm, _) in enumerate(t["sps"]) if nm == op["name"])
            t["writes"] = dict(t["sps"][i][1])
            t["sps"] = t["sps"][:i + 1]
        elif kind == "abort":
            active.pop(op["txn"])
        elif kind == "commit":
            t = active.pop(op["txn"])
            ts = clock + 1
            cand = dict(id=("T", op["txn"]), obs=dict(t["obs"]),
                        writes={k: ts for k in t["writes"]})
            if check(participants(cand)):
                clock = ts
                committed.append(cand)
                for k, v in t["writes"].items():
                    versions.setdefault(k, []).append((ts, cand["id"], v))
                    retained.setdefault(k, set()).add(ts)
                out.append("committed")
            else:
                out.append("aborted")
        elif kind == "open_snapshot":
            clock += 1
            snaps[op["snap"]] = dict(start=clock, obs={}, open=True)
        elif kind == "close_snapshot":
            snaps[op["snap"]]["open"] = False
        elif kind == "gc":
            readers = [t["start"] for t in active.values()]
            readers += [s["start"] for s in snaps.values() if s["open"]]
            for k in retained:
                need = {versions[k][-1][0]} | {vis(k, r)[0] for r in readers}
                retained[k] &= need
        elif kind == "stats":
            out.append({k: len(v) for k, v in sorted(retained.items()) if v})
    return out


if __name__ == "__main__":
    script = json.load(open(sys.argv[1]))
    print(json.dumps(run(script["ops"], sys.argv[2] if len(sys.argv) > 2 else "search")))
