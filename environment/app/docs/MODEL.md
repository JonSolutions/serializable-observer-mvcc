# txnstore behavioural contract

This is the contract the harness relies on. If the engine and this document
disagree, the engine is wrong.

## Scripts and output

A script is `{"ops": [...]}`. Each op is an object with an `"op"` field:

| op | fields | produces a result |
|----|--------|-------------------|
| `begin` | `txn` | no |
| `read` | `key` and exactly one of `txn` / `snap` | the value, or `null` |
| `write` | `txn`, `key`, integer `value` | no |
| `savepoint` | `txn`, `name` | no |
| `rollback_to` | `txn`, `name` | no |
| `commit` | `txn` | `"committed"` or `"aborted"` |
| `abort` | `txn` | no |
| `open_snapshot` | `snap` | no |
| `close_snapshot` | `snap` | no |
| `gc` | none | no |
| `stats` | none | object mapping key to retained version count |

`python3 -m txnstore run SCRIPT.json OUT.json` writes `{"results": [...]}`
with one entry per result-producing op, in script order. `model.py` rejects
malformed scripts (unknown or finished transactions, reused names, ...);
everything below assumes a well-formed script.

## Time and visibility

The store has one logical clock. `begin`, `open_snapshot` and every commit
that succeeds each take the next tick. A commit that succeeds turns each key
the transaction last wrote into a new *version* stamped with that tick.
Every transaction and every snapshot reads a single frozen state: for each
key, the newest version stamped before the tick at which it began or
opened. If there is no such version, the read returns `null`. Within a
transaction, a key it has written reads back its own most recent write.
Writing the same key twice keeps only the second value.

`rollback_to` undoes every write the transaction made after the named
savepoint (the most recent one with that name). The savepoint itself
remains, and savepoints set after it are released. Rolling back undoes
writes only. It does not undo anything the transaction has already seen.

## Observations

An *observation* is something the store has told a party about committed
state: for a key, which committed version its frozen state holds there, or
that it holds none. Telling is irreversible. Once a party has been shown
something, that remains shown permanently, no matter
what the party writes or undoes afterwards. A transaction reading back its
own uncommitted write is not being told anything about committed state.

A snapshot differs from a transaction in one respect. While it is open, the
store has promised it that *whatever* it asks next will be answered from its
frozen state, consistently. That promise covers its frozen state as a whole,
so for the purposes of the commit rule an open snapshot is accountable for
all of it. Closing a snapshot withdraws the promise, and afterwards the
snapshot has been shown exactly what it was actually given.

## Commit rule

A history is *serializable* when the committed transactions and the
snapshots can be put into a single sequence such that:

1. for every key, the transactions that wrote it appear in the order in
   which their versions were stamped; and
2. every observation holds in that sequence: the version a party observed
   for key k was written by the last writer of k placed before it in the
   sequence, not counting the party itself (or, for a `null` observation,
   no writer of k is placed before it).

`commit` must succeed exactly when committing the transaction leaves the
history serializable. Otherwise the transaction ends as `"aborted"` and
nothing it did takes effect. The store must never refuse a commit the rule
allows, and never accept one it forbids. Explicitly aborted transactions,
failed commits, and transactions still running at the end of the script
never count as committed. Their observations bind nobody.

## Garbage collection and `stats`

`stats` reports, for every key that has at least one retained version, how
many versions of it the store currently retains. Versions are retained from
the moment they are created until a `gc` discards them. A `gc` discards
exactly the versions that nothing could read any more. It keeps the newest
version of each key, plus every version that is the visible version of that
key for some running transaction or open snapshot, and discards the rest.

`gc` must be unobservable in every other way. Running it, skipping it, or
running it at a different point in the script must never change any read
result or any commit outcome.
