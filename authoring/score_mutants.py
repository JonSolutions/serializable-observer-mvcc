import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import harness, gen
HERE = pathlib.Path(__file__).resolve().parent
REF = HERE.parent / "solution" / "reference_engine.py"
def corpus(n, big=False):
    for seed in range(n):
        if big:
            yield gen.gen(50_000 + seed, n_ops=200, n_keys=4 + seed % 4, max_live=4 + seed % 3)
        else:
            yield gen.gen(90_000 + seed, n_ops=30 + seed % 20, n_keys=2 + seed % 3, max_live=2 + seed % 3)
if __name__ == "__main__":
    cases = list(corpus(300)) + list(corpus(60, True))
    gold = [harness.run(REF, c) for c in cases]
    for m in sorted((HERE / "mutants").glob("m_*.py")):
        fails = 0
        for c, g in zip(cases, gold):
            try:
                ok = harness.run(m, c) == g
            except Exception:
                ok = False
            fails += not ok
        print(f"{m.stem:40s} caught by {fails:3d}/{len(cases)} random scripts")
