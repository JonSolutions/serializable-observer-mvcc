"""Command line driver: ``python3 -m txnstore run SCRIPT.json OUT.json``."""
import json

from .engine import Store
from .model import validate


def run_ops(ops):
    validate(ops)
    store = Store()
    results = []
    for op in ops:
        kind = op["op"]
        if kind == "begin":
            store.begin(op["txn"])
        elif kind == "read":
            if "txn" in op:
                results.append(store.read(op["txn"], op["key"]))
            else:
                results.append(store.snapshot_read(op["snap"], op["key"]))
        elif kind == "write":
            store.write(op["txn"], op["key"], op["value"])
        elif kind == "savepoint":
            store.savepoint(op["txn"], op["name"])
        elif kind == "rollback_to":
            store.rollback_to(op["txn"], op["name"])
        elif kind == "commit":
            results.append("committed" if store.commit(op["txn"]) else "aborted")
        elif kind == "abort":
            store.abort(op["txn"])
        elif kind == "open_snapshot":
            store.open_snapshot(op["snap"])
        elif kind == "close_snapshot":
            store.close_snapshot(op["snap"])
        elif kind == "gc":
            store.gc()
        elif kind == "stats":
            results.append({str(k): int(v) for k, v in store.stats().items()})
    return results


def main(argv):
    if len(argv) != 3 or argv[0] != "run":
        print("usage: python3 -m txnstore run SCRIPT.json OUT.json")
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        script = json.load(fh)
    results = run_ops(script["ops"])
    with open(argv[2], "w", encoding="utf-8") as fh:
        json.dump({"results": results}, fh, sort_keys=True)
        fh.write("\n")
    return 0
