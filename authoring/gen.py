"""Deterministic random script generator for txnstore."""
import random


def gen(seed, n_ops=40, n_keys=3, max_live=3, p_snap=0.15, p_sp=0.1, p_gc=0.08,
        p_stats=0.05, p_abort=0.08, value_range=9):
    r = random.Random(seed)
    keys = [chr(ord("a") + i) for i in range(n_keys)]
    ops = []
    live, sps, snaps = [], {}, []
    tn = sn = 0
    while len(ops) < n_ops:
        x = r.random()
        if (not live or x < 0.18) and len(live) < max_live:
            tn += 1
            t = f"t{tn}"
            live.append(t); sps[t] = []
            ops.append({"op": "begin", "txn": t})
            continue
        x = r.random()
        if x < p_snap:
            if snaps and r.random() < 0.45:
                s = r.choice(snaps); snaps.remove(s)
                ops.append({"op": "close_snapshot", "snap": s})
            else:
                sn += 1; s = f"s{sn}"; snaps.append(s)
                ops.append({"op": "open_snapshot", "snap": s})
            continue
        x -= p_snap
        if x < p_gc:
            ops.append({"op": "gc"}); continue
        x -= p_gc
        if x < p_stats:
            ops.append({"op": "stats"}); continue
        x -= p_stats
        if snaps and r.random() < 0.15:
            ops.append({"op": "read", "snap": r.choice(snaps), "key": r.choice(keys)}); continue
        if not live:
            continue
        t = r.choice(live)
        y = r.random()
        if y < p_sp:
            if sps[t] and r.random() < 0.5:
                nm = r.choice(sps[t])
                del sps[t][sps[t].index(nm) + 1:]
                ops.append({"op": "rollback_to", "txn": t, "name": nm})
            else:
                nm = f"p{r.randint(0, 3)}"; sps[t].append(nm)
                ops.append({"op": "savepoint", "txn": t, "name": nm})
        elif y < 0.5:
            ops.append({"op": "read", "txn": t, "key": r.choice(keys)})
        elif y < 0.78:
            ops.append({"op": "write", "txn": t, "key": r.choice(keys), "value": r.randint(0, value_range)})
        else:
            live.remove(t)
            ops.append({"op": "abort" if r.random() < p_abort else "commit", "txn": t})
    for t in live:
        ops.append({"op": "commit", "txn": t})
    ops.append({"op": "gc"}); ops.append({"op": "stats"})
    return ops
