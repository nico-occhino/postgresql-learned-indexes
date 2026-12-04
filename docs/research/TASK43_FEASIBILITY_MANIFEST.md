# Task 4.3 feasibility manifest

## Two-node network preflight — 4 December 2026

Purpose: infrastructure-only check of bidirectional TCP reachability on port 25432 between two PBS nodes. This is **not** the PostgreSQL 100K distributed gate and does not test a PostgreSQL handshake, query, scoring or correctness.

- Pushed source revision: `8f9b8c4b547fe6679cccea38a56803535929e5cc`.
- Stage: `postgresql-native-temporal-dli-20261121/task43-net-preflight.WFogQmda`; stage files are covered by `DEPLOYMENT.SHA256`.
- Job: `26276878.pbs-m1.metacentrum.cz`; queued in q_2h at submission. Request: two nodes, 1 CPU and 4 GiB per node, 1 GiB node-local scratch per node, ten minutes; total 2 CPUs and 8 GiB.
- First submission attempt specified q_4h directly and was rejected before a job ID because the queue is route-only (and has a greater minimum walltime). The single retry used the scheduler default routing queue. No previous job was canceled or altered.
- Outcome: **pending**. A successful network probe alone will not satisfy the distributed study's 100K gate.
