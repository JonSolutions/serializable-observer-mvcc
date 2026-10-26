# Design rationale

## Field and abstraction
Database internals: multiversion concurrency control. The central abstraction is the
multiversion serialization graph (MVSG) over committed transactions *and snapshot
observers*, with version order fixed to commit order (Bernstein-Goodman).

## Global invariant
After every successful commit, some serial order of all committed transactions and all
snapshots exists that respects per-key commit order and reproduces every observation.
The observations are: external transaction reads (including null reads and reads before
a rollback), the full view of each open snapshot, and the returned values of each closed
snapshot. GC reclaims payloads only, never the evidence that defines the graph.

## Plausible incomplete abstractions (each implemented in `authoring/mutants/`)
| Abstraction a shallow agent picks | Works on | Fails on (hidden family) |
|---|---|---|
| Keep SI first-committer-wins, add graph | write skew, lost update | concurrent blind writers (`blind_writers`, `rolled_back_own_write`) |
| Conservative SSI "dangerous structure" | classic anomalies | serializable histories it over-aborts (`fekete_closed_x`, random) |
| Snapshots are passive views (original txnstore) | everything without snapshots | read-only anomaly while open (`fekete_open*`, `fekete_closed_both`) |
| Open snapshots constrain only by what they read | snapshots that read eagerly | open-but-unread snapshot (`fekete_open`, `fekete_open_read_x`) |
| Closed snapshot keeps full view | open-snapshot cases | closed after partial reads (`fekete_closed_none/x/y`) |
| Only track reads that found a value | most histories | phantom-style null reads (`absent_phantom`, random) |
| Savepoint restores the read set too | no-savepoint histories | `rolled_back_lost_update`, `rolled_back_skew` |
| Watermark GC (legacy) | reads stay correct | exact `stats` (`ex3`, random) |
| Drop collected versions from the chain | cycles not crossing collected versions | `collected_pivot` |
| Forget transactions older than every live reader | cycles among recent txns | `stale_concurrent` (cycle via concurrent intermediary) |

All ten mutants plus the untouched starter score reward 0 under the real verifier
(see `validation_status.md`); the two closest-to-correct mutants fail only 9-10 of 305 cases
each, so passing needs *all* obligations at once.

## Why this is not a reskin
Previous tasks (multi-echelon replenishment; the earlier txnstore draft) centred on
procedural ledgers, policy-tree DP, or SI visibility plus watermark GC. Here the contract
is purely declarative (existence of a serial order). Correctness hinges on *what counts
as an observation* and on separating reclaimable payload from conflict evidence. No
procedure in MODEL.md can be transcribed; the agent has to derive the graph
characterization and its lifecycle rules.

## Strong-agent path
1. Read MODEL.md; recognise the commit rule as MVSG acyclicity with commit-order versions.
2. Write an exhaustive serial-order checker straight from the definition, for small
   scripts. Because it models open snapshots as "observes every key", it independently
   exposes the snapshot-lifecycle cases.
3. Implement the graph with edges derived from permanent per-key metadata. Separate
   payloads for GC. Check the new node for a cycle at commit.
4. Differential-test the two, including scripts with `gc` inserted and removed.

Expected debugging points: null-read edges, self-edges on read-then-write keys,
rollback semantics, snapshot close, and GC deleting metadata. Complexity: a
commit-time DFS over the reachable region; each script runs in milliseconds.

## Predicted low-effort attempts
* A1 reads engine.py and MODEL.md, keeps FCW, and adds read sets plus DFS. The blind-writer
  and own-write-rollback families reject it. Recovery requires noticing that the contract
  never forbids concurrent blind writes.
* A2 implements textbook SSI (rw-antidependency flags, snapshots outside). The over-abort
  and read-only-anomaly families reject it. Recovery requires moving from a sufficient
  condition to the exact one and modelling snapshots as observers.
* A3 builds an exact graph over transactions, records snapshot reads when they happen,
  and prunes old transactions in `gc` "for performance". The open-unread snapshot and
  stale-concurrent families reject it. Recovery requires the whole-view promise and a
  soundness argument about which records can ever re-enter a cycle.
These are predictions, not measurements.
