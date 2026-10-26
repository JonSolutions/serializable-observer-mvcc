import importlib.util, pathlib
_p = pathlib.Path(__file__).resolve().parents[2] / "solution" / "reference_engine.py"
_s = importlib.util.spec_from_file_location("_ref_for_mutants", _p)
ref = importlib.util.module_from_spec(_s); _s.loader.exec_module(ref)
