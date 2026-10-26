"""Basic behaviours that have always worked.  Run from /app:

    python3 -m pytest -q legacy_tests
"""
import json
import pathlib

import pytest

from txnstore.cli import run_ops
from txnstore.model import ScriptError

EXAMPLES = pathlib.Path(__file__).resolve().parents[1] / "examples"


def B(t): return {"op": "begin", "txn": t}
def R(t, k): return {"op": "read", "txn": t, "key": k}
def W(t, k, v): return {"op": "write", "txn": t, "key": k, "value": v}
def C(t): return {"op": "commit", "txn": t}
def A(t): return {"op": "abort", "txn": t}


def test_read_your_own_writes_and_last_write_wins():
    ops = [B("t"), W("t", "k", 1), W("t", "k", 2), R("t", "k"), C("t"),
           B("u"), R("u", "k"), C("u")]
    assert run_ops(ops) == [2, "committed", 2, "committed"]


def test_snapshot_is_frozen_at_open():
    ops = [B("a"), W("a", "k", 1), C("a"), {"op": "open_snapshot", "snap": "s"},
           B("b"), W("b", "k", 2), C("b"),
           {"op": "read", "snap": "s", "key": "k"}, {"op": "close_snapshot", "snap": "s"}]
    assert run_ops(ops) == ["committed", "committed", 1]


def test_transaction_does_not_see_later_commits():
    ops = [B("r"), B("w"), W("w", "k", 9), C("w"), R("r", "k"), C("r")]
    assert run_ops(ops) == ["committed", None, "committed"]


def test_abort_discards_writes():
    ops = [B("t"), W("t", "k", 1), A("t"), B("u"), R("u", "k"), C("u")]
    assert run_ops(ops) == [None, "committed"]


def test_rollback_to_savepoint_restores_writes():
    ops = [B("t"), W("t", "k", 1), {"op": "savepoint", "txn": "t", "name": "p"},
           W("t", "k", 2), W("t", "j", 3), {"op": "rollback_to", "txn": "t", "name": "p"},
           R("t", "k"), R("t", "j"), C("t")]
    assert run_ops(ops) == [1, None, "committed"]


def test_stats_counts_versions_before_any_gc():
    ops = [B("a"), W("a", "k", 1), C("a"), B("b"), W("b", "k", 2), C("b"), {"op": "stats"}]
    assert run_ops(ops) == ["committed", "committed", {"k": 2}]


def test_malformed_script_is_rejected():
    with pytest.raises(ScriptError):
        run_ops([R("ghost", "k")])


def test_first_example():
    script = json.loads((EXAMPLES / "ex1.json").read_text())
    expected = json.loads((EXAMPLES / "ex1_expected.json").read_text())
    assert run_ops(script["ops"]) == expected["results"]
