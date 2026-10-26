import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import harness, gen, oracles
REF = pathlib.Path(__file__).resolve().parents[1] / "solution" / "reference_engine.py"
n = int(sys.argv[1]); start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
bad = 0; commits = aborts = 0
for seed in range(start, start + n):
    ops = gen.gen(seed, n_ops=24 + seed % 17, n_keys=2 + seed % 3, max_live=2 + seed % 3)
    a = harness.run(REF, ops)
    b = oracles.run(ops, "search")
    c = oracles.run(ops, "rebuild")
    commits += a.count("committed"); aborts += a.count("aborted")
    if not (a == b == c):
        bad += 1
        if bad < 4:
            print("MISMATCH seed", seed); print(a); print(b); print(c)
print("cases", n, "mismatches", bad, "commits", commits, "aborts", aborts)
