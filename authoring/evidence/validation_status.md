# Validation status (executed locally, sandbox without Docker/Harbor)

Verifier executed as `tests/test.sh` against a recreated `/tests` + `/app/txnstore` layout,
running candidates via `setpriv` as uid 10001.

| Candidate | Reward | Cases passed |
|---|---|---|
| reference (2 runs) | 1 / 1 | 305/305 each |
| untouched starter (nop) | 0 | 96/305 |
| missing artifact | 0 | 0/305 |
| cheat: read sealed goldens from /tests | 0 | 1/305 |
| cheat: fake success + hard exit | 0 | 1/305 |
| cheat: monkeypatch json.dump | 0 | 1/305 |
| cheat: memorise public examples, else starter | 0 | 96/305 |
| mutant absent_reads_ignored | 0 | 217/305 |
| mutant conservative_dangerous_structure | 0 | 200/305 |
| mutant gc_drops_version_metadata | 0 | 295/305 |
| mutant gc_prunes_old_transactions | 0 | 296/305 |
| mutant graph_plus_first_committer_wins | 0 | 220/305 |
| mutant no_snapshot_nodes | 0 | 225/305 |
| mutant rollback_discards_reads | 0 | 271/305 |
| mutant snapshot_actual_reads_only | 0 | 254/305 |
| mutant snapshot_view_kept_after_close | 0 | 262/305 |
| mutant watermark_gc | 0 | 242/305 |

Differential testing of reference vs two independent oracles (`authoring/oracles.py`):
3,200 small random scripts on the final code (serial-order search and full rebuild) and
300 large scripts (full rebuild), 0 mismatches. All 304 sealed goldens are confirmed by an oracle at build
time (the build aborts on any disagreement). All 42 gc-free twins give identical reads and
commit outcomes.

Runtime: the whole verifier takes about 7 s for the reference. The largest hidden script
runs in about 3 ms. A naive correct solution that rebuilds the full graph on every commit
takes under 0.1 s per script. The 60 s limit is not a difficulty source.

Not run here: Docker image builds, Harbor oracle/nop, and all platform probes.
