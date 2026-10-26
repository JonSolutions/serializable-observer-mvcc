import sys, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import harness, gen, oracles
REF = pathlib.Path(__file__).resolve().parents[1] / "solution" / "reference_engine.py"
bad = 0; worst = 0
for seed in range(int(sys.argv[1])):
    ops = gen.gen(10_000 + seed, n_ops=300 + 40 * (seed % 5), n_keys=3 + seed % 6, max_live=3 + seed % 4)
    t0 = time.time(); a = harness.run(REF, ops); worst = max(worst, time.time() - t0)
    c = oracles.run(ops, "rebuild")
    if a != c:
        bad += 1; print("MISMATCH", seed)
print("large cases", sys.argv[1], "mismatches", bad, "worst ref sec %.3f" % worst)
