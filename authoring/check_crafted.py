import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import harness, crafted, oracles
HERE = pathlib.Path(__file__).resolve().parent
REF = HERE.parent / "solution" / "reference_engine.py"
mut = sorted((HERE / "mutants").glob("m_*.py"))
for fam in crafted.FAMILIES:
    caught = {m.stem: 0 for m in mut}; n = 0; agree = True
    for seed in range(6):
        ops = crafted.build(fam, seed, [0, 8, 14][seed % 3])
        g = harness.run(REF, ops)
        agree &= g == oracles.run(ops, "search") == oracles.run(ops, "rebuild")
        n += 1
        for m in mut:
            try: ok = harness.run(m, ops) == g
            except Exception: ok = False
            caught[m.stem] += not ok
    hit = ", ".join(f"{k[2:]}={v}" for k, v in caught.items() if v)
    print(f"{fam:26s} oracle_agree={agree}  catches: {hit}")
