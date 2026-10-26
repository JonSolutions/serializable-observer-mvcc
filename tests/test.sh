#!/bin/bash
set -u
umask 077
mkdir -p /logs/verifier
chmod 0700 /logs/verifier
printf '0\n' > /logs/verifier/reward.txt
set +e
cd /tests && CTRF_OUT=/logs/verifier/ctrf.json python3 -m pytest -q -p no:cacheprovider /tests/test_hidden.py
status=$?
set -e
if [ ! -s /logs/verifier/ctrf.json ]; then
cat > /logs/verifier/ctrf.json <<'JSON'
{"results":{"tool":{"name":"pytest"},"summary":{"tests":1,"passed":0,"failed":1,"skipped":0,"pending":0,"other":0,"start":0,"stop":0},"tests":[{"name":"verifier-startup","status":"failed","duration":0,"message":"pytest did not produce CTRF output"}]}}
JSON
fi
if [ "$status" -eq 0 ]; then
  printf '1\n' > /logs/verifier/reward.txt
fi
chmod 0600 /logs/verifier/reward.txt /logs/verifier/ctrf.json 2>/dev/null || true
exit 0
