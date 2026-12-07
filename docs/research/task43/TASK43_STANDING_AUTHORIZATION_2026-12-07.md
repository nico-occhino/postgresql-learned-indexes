# Task 4.3 standing authorisation — 7 December 2026

The author authorises implementation, tests, explicit-path commits and non-force pushes on `research/cli-postgresql-20261128`, plus F-PG cluster build, smoke, timing and validation rehearsal jobs. Primary F-PG windows require the author's **freeze F-PG**. M-PG base/enforcement/build jobs and D-PG feasibility are authorised under the same plan; their primary evaluations require their respective author freezes.

All jobs request 8 CPUs and 96 GB per node (except the authorised memory-cap variable), at most 24 h; no extensions. Use at most 12 PostgreSQL jobs queued/running. Multi-node jobs use scatter placement within one AMD cluster, node-specific scratch, per-job ports and separate server shutdown before checksumming. Every submission starts in its sealed stage and verifies `inputs.sha256`. Runtimes must be built on the cluster inside the pinned container; no WSL binaries may enter a cluster stage.

Engineering failures before primary rows permit at most **two retries per stage**, each recorded with its cause and fix. After a second failed retry, stop the stage and ask. Every attempt is retained. Primary-row reruns, changes to frozen rules, study freezes, out-of-limit jobs and evidence deletion remain author decisions. Qdrant is read-only; A13 remains deferred. No test-panel tuning and no measurements invented.

Order: F-PG build → smoke → timing rerun of 26327337 → measured projections → 100K validation rehearsal → validation grid selection → author freeze → primary windows. M-PG follows without delaying F-PG; D-PG two-node feasibility must pass by 20 December, otherwise report not completed and run no D-PG primary. Results freeze remains approximately 10 January 2027. Results require the Qdrant-side independent check before release; provide frozen input lists and output hashes for it. Keep daily STATUS.md and milestone messages accurate.

This standing authorisation supersedes the earlier requirement to ask separately for Task 4.3 build/smoke/timing/rehearsal submissions and staging pushes. It does not authorise primary data before the relevant freeze.
