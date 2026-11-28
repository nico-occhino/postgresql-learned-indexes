# PostgreSQL CLI replication readiness

## Implemented and verified locally

The [primary driver](../../native/cli/experiments/run_primary.py)
replays the sealed plan into a private PostgreSQL instance, uses the
frozen trainer settings and the shared capacity field, records a native
census after each build or maintenance, and saves exact sequential SQL
gold, named CLI plans and the actual native score counters for every
query and budget. Source overlap and strict overlap are saved next to
G1 recall. Latency in these receipts is diagnostic traced wall time.
Untraced server latency is outside the current work-comparison release.

The [independent validator](../../native/cli/experiments/validate_primary.py)
replays the mutation ledger itself. It checks every expected record,
native versus sequential plans, score counters, ordered IDs and
strict/source/G1 recall. It independently recomputes the first ordered
query of each batch/panel in Float64, checks the stored-byte sample at
both endpoints, and requires exhaustive G1 ≥ 0.999. The paired analysis
requires matching validated artifacts, recomputes first crossings over
10,000 paired, batch-stratified draws, and reports non-attainment and
invalid draws.

The two-arm synthetic PostgreSQL 18.6 rehearsal used 168 vectors,
three snapshots per arm, four queries and four settings. It verified
96 search rows, six independent Float64 audits, and 576 read-back
rows in total. The validator rejected an impossible score counter in
each arm and the paired analysis completed all 10,000 draws. Three
offline analysis tests cover first crossing, the fixed-work bracket and
invalid draws. The first rehearsal exposed inconsistent identifier
quoting in the shared COPY/census calls. Both calls now use the same
typed SQL identifier and the fresh-cluster rehearsal passed.

```sh
CLI_REPLICATION_TEST_PYTHON="$PINNED_PYTHON" \
  bash native/lmi/tests/run_wsl.sh --learned --corruption
python -m unittest discover -s tests
```

The staged PBS wrapper invokes the reviewed driver and validator
from the archived source revision. The release bundle must supply:

- `job.json`, `selection.json`, `frozen_protocol.sha256` and
  `plan/plan.json` with its hashed mutation, query-ID, query and source
  gold payloads, plus the exact corpus prefix as `corpus.f16le`.
- `runtime.tar.gz` with relocatable `postgres/` and `python/`
  trees. The PostgreSQL tree follows the PostgreSQL 18 package layout
  and contains the pinned extension artifacts. The Python tree
  includes the pinned CPU trainer and Psycopg.
- `release.json` with pushed source revision, native binary and
  extension checksums, and the checksum of `gates.json`.
  The gate receipt binds the same source/binary to G1, G2, the G3 twin,
  G4, G5, G6 and the two-trigger DEDRIFT fixture. The in-job G1
  checks run again. A platform-equivalent release receipt and the
  actual MetaCentrum runtime packaging remain to be verified.

## Resource admission

`python -m native.cli.experiments.project_resources W1 "$LEDGER" --hours 24`
reads workload metadata only. With the existing seed-20261202
ledger sizes it gives the following floors per arm and seed for
the current runner, counting exact SQL gold, the native exhaustive
control, and the nominal grid at min(budget, live rows).

| Workload | Minimum vector-score computations | Average scores/s required in 24 h |
|---|---:|---:|
| W1 | 45,964,500,000 | 531,997 |
| W2 | 19,246,500,000 | 222,760 |
| W3 | 121,039,050,000 | 1,400,915 |

These are arithmetic work requirements. Bucket overshoot,
training, visibility probes, planning, validation, I/O and queues
add work. Existing G6 elapsed time covers only short correctness
prefixes. It cannot establish the full-panel operator rate or
resource headroom. Walltimes remain unset. Resource admission
requires the agreed release runtime and a permitted representative
throughput check, or an author-approved batch-window split before
freeze. No rows or batches can be dropped to fit a queue.

## Current blockers

Qdrant selected b_max = 500 for the two MLP arms from its W1
validation pilot. The exploratory C-CLI choice still has no
published selection receipt. The initial W3 calibration stopped
during startup before scoring or training. The separately authorized
corrected calibration, `26087302.pbs-m1.metacentrum.cz`, passed
and has a verified archive. See the [calibration record](CLI_PG_W3_CALIBRATION.md).
The 1.5× requests exceed 24 hours for W1 and W3. The author must
approve the job partition and the C-CLI selection must be pinned
before freeze. The replication protocol and separate submission
authorization remain open. No replication test panels were opened.

The final synthetic rehearsal also passed against a local release
candidate compiled from the pinned pgvector overlay with
`gcc -O2 -ffp-contract=off -fPIC -shared` and no fixture source.
`nm -D` found neither CLI fixture symbol. The candidate
`vector.so` SHA-256 is
`4104dff09e40cc549175a578982c50388a8b0fd951080db601029a4c62cac3b7`.
This is local binary evidence. The MetaCentrum binary/runtime gate
must validate the exact artifacts staged there. The full WSL
learned and corruption run passed 43 checkpoints and the offline
suite passed 64 tests.
