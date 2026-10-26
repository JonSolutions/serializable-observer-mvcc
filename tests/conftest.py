"""Write a CTRF report with one entry per collected test (parametrized cases
included) to the path in $CTRF_OUT."""
import json
import os
import time

_RESULTS = {}
_START = time.time()


def pytest_runtest_logreport(report):
    name = report.nodeid
    prev = _RESULTS.get(name)
    if report.when == "call" or report.outcome == "failed" or (report.when == "setup" and report.skipped):
        status = {"passed": "passed", "failed": "failed", "skipped": "skipped"}[report.outcome]
        if prev is None or prev["status"] == "passed":
            _RESULTS[name] = {"name": name, "status": status,
                              "duration": int(report.duration * 1000),
                              "message": str(report.longrepr)[-800:] if report.failed else ""}


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("CTRF_OUT")
    if not path:
        return
    tests = list(_RESULTS.values())
    if not tests:
        tests = [{"name": "verifier-collection", "status": "failed", "duration": 0,
                  "message": f"no tests ran (pytest exit status {int(exitstatus)})"}]
    summary = {"tests": len(tests), "passed": sum(t["status"] == "passed" for t in tests),
               "failed": sum(t["status"] == "failed" for t in tests),
               "skipped": sum(t["status"] == "skipped" for t in tests),
               "pending": 0, "other": 0,
               "start": int(_START * 1000), "stop": int(time.time() * 1000)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"results": {"tool": {"name": "pytest"}, "summary": summary, "tests": tests}}, fh)
