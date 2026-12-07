# PostgreSQL learned indexes

Codex owns implementation. Claude Code may independently review committed changes.

## Development environment

WSL is the canonical development environment. Codex owns PostgreSQL at
`/home/nicoo/work/postgresql-learned-indexes`. Claude Code owns Qdrant at
`/home/nicoo/work/qdrant`. GitHub stores shared committed source. Use temporary Git
worktrees for isolated tasks and keep one long-lived clone per project. Run Windows
compatibility checks in CI or a temporary checkout.

Start from [the current R3 handoff](docs/research/handoffs/CODEX_HANDOFF_2026-11-24.md).
The 22 November Claude Code handoff records the earlier Windows workflow.

## Research workflow

- Record the worktree, branch, HEAD, dirty paths, objective and observable acceptance criteria. One writer per worktree. Review a pinned commit in another checkout.
- Find the prior experiment and native call path first. State the invariant, ownership and failure cases before choosing the smallest maintainable change. Explain consequential trade-offs.
- Reproduce confirmed defects with deterministic regression fixtures. Exercise the normal entry point and failure/retry path. Report separately what compiled and what ran.
- Preserve immutable inputs, raw logs, failed runs and negative results. Report verified observations, hypotheses and open risks separately. Attribute every measurement, reference and test outcome to evidence.
- Search narrowly, keep full logs on disk, summarize relevant excerpts. Reuse artifacts only after matching source, inputs, flags and environment. Poll at meaningful intervals.
- Commit verified work in logical units. Reserve independent review and expensive reasoning for material risk. Review the actual diff. Resolve confirmed defects and update the existing experiment record before a fresh session.
- Keep credentials, local machine details, personal material and private research outputs outside tracked public files. Job submission and cancellation each require explicit task authorization.

## Engine checks

Start from the extension SQL and AM callbacks in native/lmi and the relevant DLI harness in native/dli. Trace planner selection, ordered scans, heap TID visibility, buffer pins/content locks, relation locks and memory-context lifetimes. Use native PostgreSQL/pgvector mechanisms. Distinguish frozen LMI, DLI publication/maintenance and proposed CLI capabilities at this SHA.
Exercise install and supported upgrade paths in disposable clusters. Check MVCC across old snapshots, deleted TIDs and VACUUM, WAL replay after crash, rollback, concurrent access and retry. Verify named plans and results through ordinary SQL.
Compare vector and halfvec with an oracle on the stored values. Report any difference against original Float32 gold separately. Keep sequential exact scans, IVFFlat and HNSW settings and plans in the experiment record.
On Linux use the dependency setup in .github/workflows/native-lmi.yml, then `python3 -m unittest discover -s tests -v` and `bash native/lmi/tests/run_wsl.sh --learned --corruption`. Locate DLI-specific fixtures at the current SHA for DLI claims.
On Windows use an x64 MSVC developer shell and matching server headers. Run `.\native\lmi\build_windows.ps1 -Stage $stage` then `.\native\lmi\tests\run_windows.ps1 -Stage $stage -Scratch $scratch` with fresh caller-owned directories. Record the tested platform and actual coverage.
