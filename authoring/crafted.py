"""Hand-designed interaction patterns, each embedded in deterministic noise.

Every pattern is a *core* history on its own keys and transaction names; the
noise is an independent random history on disjoint keys.  Merging keeps the
relative order inside each part.  Ground truth is never assumed from the
pattern: every output is recomputed by the reference and by the independent
oracles.
"""
import random
import gen


def B(t): return {"op": "begin", "txn": t}
def R(t, k): return {"op": "read", "txn": t, "key": k}
def W(t, k, v): return {"op": "write", "txn": t, "key": k, "value": v}
def C(t): return {"op": "commit", "txn": t}
def SP(t, n): return {"op": "savepoint", "txn": t, "name": n}
def RB(t, n): return {"op": "rollback_to", "txn": t, "name": n}
def OS(s): return {"op": "open_snapshot", "snap": s}
def RS(s, k): return {"op": "read", "snap": s, "key": k}
def CS(s): return {"op": "close_snapshot", "snap": s}
GC = {"op": "gc"}
ST = {"op": "stats"}


def fekete(r, snap_mode):
    """Read-only anomaly: a snapshot taken between two writers."""
    x, y = r.sample(["x", "y", "acct", "bal", "u", "v"], 2)
    ops = [B("w0"), W("w0", x, 0), W("w0", y, 0), C("w0"),
           B("pay"), R("pay", x), R("pay", y),
           B("dep"), R("dep", y), W("dep", y, 20), C("dep"),
           OS("s")]
    if snap_mode == "open":
        pass
    elif snap_mode == "read_x":
        ops += [RS("s", x)]
    elif snap_mode == "read_y":
        ops += [RS("s", y)]
    elif snap_mode == "read_both":
        ops += [RS("s", x), RS("s", y)]
    close = snap_mode.startswith("closed")
    if close:
        which = snap_mode.split("_", 1)[1]
        ops += {"none": [], "x": [RS("s", x)], "y": [RS("s", y)],
                "both": [RS("s", y), RS("s", x)]}[which] + [CS("s")]
    ops += [GC, W("pay", x, -11), C("pay"), ST]
    if not close:
        ops += [RS("s", x), RS("s", y), CS("s")]
    ops += [B("aud"), R("aud", x), R("aud", y), C("aud")]
    return ops


def collected_pivot(r):
    """Cycle whose middle edge points at a version that GC collected."""
    x, y, z = r.sample(["x", "y", "z", "k1", "k2", "k3"], 3)
    ops = [B("n"), B("w0"), W("w0", x, 1), C("w0"),
           B("c"), R("c", x), W("c", z, 5), C("c"),
           B("w1"), W("w1", x, 2), R("w1", y), C("w1")]
    for i in range(r.randint(1, 3)):
        ops += [B(f"w{2+i}"), W(f"w{2+i}", x, 3 + i), C(f"w{2+i}")]
    ops += [GC, ST, R("n", z), W("n", y, 9), C("n"), ST]
    return ops


def stale_concurrent(r):
    """Committed writer older than every live reader, still on a cycle."""
    a, b = r.sample(["a", "b", "m", "p"], 2)
    ops = [B("ti"), R("ti", a),
           B("old"), W("old", a, 7), C("old"),
           B("tf"),
           W("ti", b, 4), C("ti"),
           GC, R("tf", b), R("tf", a), GC, ST, W("tf", r.choice([a, b, "zz"]), 1), C("tf"), ST]
    return ops


def rolled_back_read(r, kind):
    x, y = r.sample(["x", "y", "h", "g"], 2)
    ops = [B("init"), W("init", x, 10), W("init", y, 10), C("init"), B("t"), B("o")]
    if kind == "lost_update":
        ops += [SP("t", "p"), R("t", x), RB("t", "p"), W("t", x, 11),
                R("o", x), W("o", x, 12), C("o"), C("t")]
    elif kind == "skew":
        ops += [SP("t", "p"), R("t", x), W("t", x, 3), RB("t", "p"), W("t", y, 0),
                R("o", y), W("o", x, 0), C("o"), C("t")]
    elif kind == "own_write_then_rollback":
        ops += [W("t", x, 5), SP("t", "p"), W("t", x, 6), R("t", x), RB("t", "p"),
                R("t", x), W("t", y, 1), R("o", y), W("o", x, 2), C("o"), C("t")]
    return ops + [GC, ST]


def absent_phantom(r):
    k, j = r.sample(["x", "y", "new", "row"], 2)
    return [B("t1"), B("t2"), R("t1", k), R("t2", j), W("t1", j, 1), W("t2", k, 1),
            C("t1"), C("t2"), GC, ST]


def blind_writers(r):
    k = r.choice(["x", "y", "cfg"])
    ops = []
    n = r.randint(2, 4)
    for i in range(n):
        ops.append(B(f"b{i}"))
    for i in r.sample(range(n), n):
        ops += [W(f"b{i}", k, i), C(f"b{i}")]
    ops += [B("rd"), R("rd", k), C("rd"), GC, ST]
    return ops


FAMILIES = {
    "fekete_open": lambda r: fekete(r, "open"),
    "fekete_open_read_x": lambda r: fekete(r, "read_x"),
    "fekete_open_read_both": lambda r: fekete(r, "read_both"),
    "fekete_closed_none": lambda r: fekete(r, "closed_none"),
    "fekete_closed_x": lambda r: fekete(r, "closed_x"),
    "fekete_closed_y": lambda r: fekete(r, "closed_y"),
    "fekete_closed_both": lambda r: fekete(r, "closed_both"),
    "collected_pivot": collected_pivot,
    "stale_concurrent": stale_concurrent,
    "rolled_back_lost_update": lambda r: rolled_back_read(r, "lost_update"),
    "rolled_back_skew": lambda r: rolled_back_read(r, "skew"),
    "rolled_back_own_write": lambda r: rolled_back_read(r, "own_write_then_rollback"),
    "absent_phantom": absent_phantom,
    "blind_writers": blind_writers,
}


def noise(seed, n):
    ops = gen.gen(seed, n_ops=n, n_keys=3, max_live=2, p_snap=0.0, p_gc=0.0, p_stats=0.0)
    out = []
    for op in ops:
        if op["op"] in ("gc", "stats"):
            continue
        op = dict(op)
        if "txn" in op:
            op["txn"] = "n" + op["txn"]
        if "key" in op:
            op["key"] = "q" + op["key"]
        out.append(op)
    return out


def build(family, seed, noise_ops):
    r = random.Random(seed)
    core = FAMILIES[family](r)
    if noise_ops == 0:
        return core
    nz = noise(seed * 7 + 3, noise_ops)
    merged, i, j = [], 0, 0
    while i < len(core) or j < len(nz):
        if j >= len(nz) or (i < len(core) and r.random() < 0.55):
            merged.append(core[i]); i += 1
        else:
            merged.append(nz[j]); j += 1
    return merged
