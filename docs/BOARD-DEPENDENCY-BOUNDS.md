# Bounded dependency analysis

`task-dependencies` keeps a complete task observation and validates the transaction evidence needed for a dependency review. Its analysis allows at most 100,000 filesystem entries, 10,000 tasks, 32 links per task, and 256 MiB actually read. Repeated reads and required transaction-image validation consume that byte budget. Each file remains limited to 2 MiB; symlinks, special files, excessive directory depth, incomplete transactions and oversized reports still fail closed.

Retained committed transaction images can grow much larger than the current analysis. Unused images remain covered by the entry, file-size and path checks, but their total stored size is not charged as if all their contents had been read. Referenced review images and aborted-before-prepare evidence are read and charged when their integrity is checked. No history is deleted or archived by this analysis.

The scoped read budget ends before a task transaction starts. A byte-budget refusal cannot begin a dependency metadata write, and publication/recovery does not inherit an almost exhausted analysis budget. Caller identity, expected revisions, dependency cycles, transaction checksums and task lifecycle rules are unchanged. A successful scan remains advisory; it does not accept a prerequisite or unblock a task.

The regression suite in `components/board-system/tests/test_dependency_scan.py` checks retained-image growth, real list/set/review behavior, required-image and aborted-evidence accounting, read growth after stat, imported readers, stale revisions, peer ownership and path/entry/file limits. These are isolated infrastructure fixtures, not live project acceptance.
