"""Build /tests/cases: each file holds a script and its sealed expected output.

Small scripts are confirmed by the serial-order search oracle, large ones by
the full-rebuild oracle; any disagreement aborts the build."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import harness, gen, crafted, oracles
ROOT = pathlib.Path(__file__).resolve().parents[1]
REF = ROOT / "solution" / "reference_engine.py"
OUT = ROOT / "tests" / "cases"
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.json"):
    f.unlink()

def emit(name, ops, oracle):
    exp = harness.run(REF, ops)
    if exp != oracles.run(ops, oracle):
        raise SystemExit(f"oracle disagreement on {name}")
    (OUT / f"{name}.json").write_text(json.dumps({"ops": ops, "expected": exp},
                                                  separators=(",", ":")) + "\n")
    return ops

count = 0
strip_sources = []
for fam in crafted.FAMILIES:
    for i in range(12):
        ops = crafted.build(fam, 1000 + i, [0, 6, 12, 20][i % 4])
        emit(f"x_{fam}_{i}", ops, "search"); count += 1
        if i in (1, 2):
            strip_sources.append((f"x_{fam}_{i}", ops))
for i in range(70):
    ops = gen.gen(200_000 + i, n_ops=30 + i % 25, n_keys=2 + i % 3, max_live=2 + i % 3)
    emit(f"r_small_{i:02d}", ops, "search"); count += 1
    if i % 5 == 0:
        strip_sources.append((f"r_small_{i:02d}", ops))
for i in range(24):
    ops = gen.gen(300_000 + i, n_ops=450 + 25 * (i % 4), n_keys=4 + i % 7, max_live=3 + i % 4,
                  p_snap=0.12 + 0.02 * (i % 3))
    emit(f"r_large_{i:02d}", ops, "rebuild"); count += 1
for name, ops in strip_sources:
    # GC must be invisible: the same history without any gc gives the same
    # reads and commit outcomes (only the retained-version counts differ).
    emit(name + "_nogc", [o for o in ops if o["op"] != "gc"], "search"); count += 1
print("cases", count)
