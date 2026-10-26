"""Script validity checker.

This module only decides whether a script is *well formed* (every operation
refers to a live transaction or snapshot, names are unique, values are
integers, ...).  It says nothing about what the store should answer; that is
the job of ``engine.py`` and the contract in ``docs/MODEL.md``.
"""

TXN_OPS = {"begin", "write", "commit", "abort", "savepoint", "rollback_to"}
SNAP_OPS = {"open_snapshot", "close_snapshot"}
GLOBAL_OPS = {"gc", "stats"}
ALL_OPS = TXN_OPS | SNAP_OPS | GLOBAL_OPS | {"read"}


class ScriptError(ValueError):
    pass


def _name(op, field, i):
    v = op.get(field)
    if not isinstance(v, str) or not v:
        raise ScriptError(f"op {i}: '{field}' must be a non-empty string")
    return v


def validate(ops):
    if not isinstance(ops, list):
        raise ScriptError("'ops' must be a list")
    seen_txn, live_txn = set(), {}
    seen_snap, live_snap = set(), set()
    for i, op in enumerate(ops):
        if not isinstance(op, dict) or op.get("op") not in ALL_OPS:
            raise ScriptError(f"op {i}: unknown operation")
        kind = op["op"]
        if kind in GLOBAL_OPS:
            continue
        if kind == "read":
            key = _name(op, "key", i)
            if ("txn" in op) == ("snap" in op):
                raise ScriptError(f"op {i}: read needs exactly one of 'txn' or 'snap'")
            if "txn" in op:
                if _name(op, "txn", i) not in live_txn:
                    raise ScriptError(f"op {i}: transaction is not active")
            elif _name(op, "snap", i) not in live_snap:
                raise ScriptError(f"op {i}: snapshot is not open")
            continue
        if kind in SNAP_OPS:
            s = _name(op, "snap", i)
            if kind == "open_snapshot":
                if s in seen_snap:
                    raise ScriptError(f"op {i}: snapshot name reused")
                seen_snap.add(s)
                live_snap.add(s)
            else:
                if s not in live_snap:
                    raise ScriptError(f"op {i}: snapshot is not open")
                live_snap.discard(s)
            continue
        t = _name(op, "txn", i)
        if kind == "begin":
            if t in seen_txn:
                raise ScriptError(f"op {i}: transaction name reused")
            seen_txn.add(t)
            live_txn[t] = []
            continue
        if t not in live_txn:
            raise ScriptError(f"op {i}: transaction is not active")
        if kind == "write":
            _name(op, "key", i)
            v = op.get("value")
            if not isinstance(v, int) or isinstance(v, bool):
                raise ScriptError(f"op {i}: value must be an integer")
        elif kind == "savepoint":
            live_txn[t].append(_name(op, "name", i))
        elif kind == "rollback_to":
            stack = live_txn[t]
            name = _name(op, "name", i)
            if name not in stack:
                raise ScriptError(f"op {i}: unknown savepoint")
            # rolling back releases every savepoint set after the target
            del stack[len(stack) - stack[::-1].index(name):]
        else:  # commit / abort
            del live_txn[t]
    return True
