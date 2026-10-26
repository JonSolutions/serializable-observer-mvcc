# serializable-observer-mvcc

## Difficulty

A database engine must never let concurrent transactions produce a result that
no one-at-a-time ordering could have produced. The legacy store refuses a
commit only when two transactions wrote the same key (the usual
"first committer wins" rule). That passes the smoke tests and the first public
example, but accepts inconsistent histories (two on-call engineers both sign
off in `ex2`) and refuses harmless ones (two transactions that only write the
same key).

A correct store accepts a commit exactly when an equivalent one-at-a-time
ordering still exists for everything that has been observed. The judgment
calls are what counts as an observation (reads that found nothing, reads made
before rolling back to a savepoint, the whole frozen view of an open snapshot,
only the returned values of a closed one) and keeping the information those
decisions need while garbage collection frees old versions. Plausible wrong
routes each pass the public examples and fail specific hidden histories (see
the ablation ladder).

The 304 hidden histories are synthetic: 168 embed hand-designed interaction
patterns in random background activity, and the rest come from seeded random
generators.

## Reference solution

`solution/reference_engine.py` keeps, for every key, the order and writer of
all committed versions for the life of the store, separately from the values
that garbage collection frees. Committed transactions and snapshots are nodes
of a graph with an edge whenever one must come before the other; a commit is
accepted exactly when it does not close a cycle. An open snapshot counts as
having read every key; a closed one only what it returned. Other valid
strategies exist; the verifier checks only the replayed results.

## Verification

`tests/test_hidden.py` collects only `/app/txnstore/engine.py`, runs it beside
pristine copies of the CLI and checker as an unprivileged user, and compares
every result of 304 held-out scripts exactly (read values, commit outcomes,
`stats`).

- Exact replay: every result equal on all 304 scripts; reference 304/304; two
  independent checkers (an exhaustive search for a one-at-a-time ordering, and
  a full graph rebuild with a topological sort) agree with every expected
  result; nearest wrong route fails 9 scripts. Results are exact values and
  outcomes, so exact equality has no method noise.
- GC invariance: 42 scripts are the same history with `gc` removed; their
  reads and commit outcomes must match the original's (checked at build time
  for every pair).

Calibration: besides the 304 held-out scripts, 3,200 small and 300 large random
histories were used for differential testing against the two independent
checkers, with zero disagreements.

## Ablation ladder

Scripts failed out of 304 for each route (sources in `authoring/mutants/`):

- Full reference: 0 failed, passes yes.
- Legacy store (first committer wins, snapshots outside the check, watermark GC; naive baseline): 209 failed, passes no.
- Conservative "dangerous structure" rule instead of the exact check: 105 failed, passes no.
- Exact check but keeps first committer wins: 85 failed, passes no.
- Reads that found nothing are not tracked: 88 failed, passes no.
- Snapshots left out of the check: 80 failed, passes no.
- Open snapshots only count what they have read so far: 51 failed, passes no.
- Watermark GC instead of exact retention: 63 failed, passes no.
- Closed snapshots keep their whole view: 43 failed, passes no.
- Rolling back a savepoint also forgets the reads: 34 failed, passes no.
- GC also discards version order information: 10 failed, passes no.
- GC forgets transactions older than every live reader: 9 failed, passes no.

## Layout

- `environment/app`: agent workspace (legacy store, contract, examples, smoke tests).
- `solution/`: reference engine and `solve.sh`.
- `tests/`: sealed verifier, pristine package copy, 304 held-out scripts, per-case CTRF.
- `authoring/`: generators, independent checkers, mutants and evidence. Not used at grading time.
