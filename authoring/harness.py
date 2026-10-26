"""Run a txnstore script through the shipped CLI with an arbitrary engine file."""
import importlib.util
import pathlib
import sys
import types

APP = pathlib.Path(__file__).resolve().parents[1] / "environment" / "app"


def load_cli(engine_path):
    pkg = types.ModuleType("txnstore_h")
    pkg.__path__ = []
    sys.modules["txnstore_h"] = pkg
    for name, path in (("model", APP / "txnstore" / "model.py"), ("engine", pathlib.Path(engine_path)),
                       ("cli", APP / "txnstore" / "cli.py")):
        spec = importlib.util.spec_from_file_location(f"txnstore_h.{name}", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[f"txnstore_h.{name}"] = mod
        spec.loader.exec_module(mod)
    return sys.modules["txnstore_h.cli"]


def run(engine_path, ops):
    return load_cli(engine_path).run_ops(ops)
