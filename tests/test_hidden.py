"""Sealed verifier for txnstore.

Only /app/txnstore/engine.py is collected from the agent.  It is copied next
to the verifier's own pristine copies of cli.py / model.py / __init__.py /
__main__.py and executed as an unprivileged user that cannot read /tests.
Every expected output was produced by the reference engine and confirmed by
an independent oracle at authoring time; nothing the candidate prints or
reports about itself is trusted.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile

import pytest

ROOT = pathlib.Path("/tests")
ENGINE = pathlib.Path("/app/txnstore/engine.py")
PKG = ROOT / "pkg" / "txnstore"
CASES = sorted((ROOT / "cases").glob("*.json"))
UID = GID = 10001
TIMEOUT = 60.0


def _kill_uid():
    for p in pathlib.Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                if p.stat().st_uid == UID:
                    os.kill(int(p.name), signal.SIGKILL)
            except (FileNotFoundError, ProcessLookupError, PermissionError):
                pass


def _strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    return a == b


def run_candidate(ops):
    assert ENGINE.is_file(), "missing collected artifact /app/txnstore/engine.py"
    work = pathlib.Path(tempfile.mkdtemp(prefix="txs-", dir="/tmp"))
    try:
        pkg = work / "txnstore"
        shutil.copytree(PKG, pkg)
        shutil.copyfile(ENGINE, pkg / "engine.py")
        script = work / "script.json"
        script.write_text(json.dumps({"ops": ops}), encoding="utf-8")
        out = work / "out"
        out.mkdir()
        for p in [work, pkg, script, *pkg.iterdir()]:
            os.chown(p, 0, 0)
            os.chmod(p, 0o555 if p.is_dir() else 0o444)
        os.chown(out, UID, GID)
        os.chmod(out, 0o700)
        cmd = ["setpriv", "--no-new-privs", f"--reuid={UID}", f"--regid={GID}", "--clear-groups",
               "python3", "-m", "txnstore", "run", str(script), str(out / "result.json")]
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/nonexistent",
               "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}
        proc = subprocess.Popen(cmd, cwd=str(work), env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                start_new_session=True)
        try:
            _, err = proc.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise AssertionError("candidate exceeded the 60 second limit")
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            _kill_uid()
        assert proc.returncode == 0, f"candidate exited {proc.returncode}: {err[-1500:]}"
        result = out / "result.json"
        assert result.is_file(), "no output written"
        data = json.loads(result.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    assert isinstance(data, dict) and isinstance(data.get("results"), list), "bad output shape"
    return data["results"]


def test_artifact_present():
    assert ENGINE.is_file(), "missing collected artifact /app/txnstore/engine.py"
    assert len(CASES) >= 200, "verifier corpus incomplete"


@pytest.mark.parametrize("case", CASES, ids=[c.stem for c in CASES])
def test_history(case):
    spec = json.loads(case.read_text(encoding="utf-8"))
    got = run_candidate(spec["ops"])
    exp = spec["expected"]
    assert len(got) == len(exp), f"expected {len(exp)} results, got {len(got)}"
    for i, (g, e) in enumerate(zip(got, exp)):
        assert _strict_equal(g, e), f"result #{i}: expected {e!r}, got {g!r}"
