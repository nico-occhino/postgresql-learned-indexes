# Sustained temporal DLI maintenance

Pre-data design recorded 26 November 2026. Engineering base
b8fcd242057ec51f010f9846e5f874fec02bc78d. Compare the locked worker with
the opt-in unlocked worker using the same release binary and storage
options. The local 59,450-row pilot found a lower writer p99
(2.44 s to 60 ms) alongside fewer publications (12 to 10).

## Workload

Use one AMD node per pair, fresh databases and identical halfvec(768)
rows from global source rows 2,100,001–2,600,000 of the pinned corpus.
Pin corpus bytes, generated trace, 128 held-out query IDs and release
binary before collecting primary measurements. Initial population:
150,000. Replay 300 fixed arrivals at a one-second interval. Each
transaction inserts 1,000 rows and deletes 100 predetermined original
rows. Four readers issue 20 requests per second each at nominal 50K,
LIMIT 30. Preserve query order and scheduled and actual starts. Disable
autovacuum in the disposable cluster and schedule explicit index-cleanup
VACUUM every 30 seconds in both arms.

Measure read/write p50/p95/p99 for service time and time since scheduled
arrival, publication delay, backlog, discarded training, publication
counts, WAL and physical bytes. Compare paired orders locked/unlocked and
unlocked/locked. After the writes stop, allow up to five minutes to drain
ready work. Record leftovers and do not omit timed-out work. Exercise a
scheduled worker restart with a committed ready buffer. Audit a named
exhaustive DLI scan against exact SQL and check live IDs and page ownership
at quiescence and after immediate shutdown/recovery of the disposable
server following a recorded durable commit.

A lower writer p99 is useful at this rate if correctness passes and
the ready backlog drains within five minutes. Compare backlog and
publication counts before attributing the latency gain to training
outside locks. No cross-engine wall-clock ratio is defined. Qdrant's
controlled 16-dimensional fixture measured busy fallbacks increasing
from about 2% at one reader to about 15% at eight. Reference
research/dli/concurrency/CONCURRENT_WORKLOAD_REPORT.md at Qdrant
2bbb962b244a0119dc60115e8ee732679b0a8521.
SHA-256 818078dd224b4636ed77af2c6becdfed9c6bd32b64d99fcc6477a650a3caf350.

Before primary measurements, finish the engineering gate, validate the
same inner runner on a reduced local trace, and pin the resource
envelope and any still-open implementation details.

## Launch evidence, 26 November 2026, pre-data

The bounded run passed the full independent trace and recovery validator:
both modes served 60 scheduled reads and 12 transactions and ran three
VACUUMs. Both restarted with ready work, published and recovered to
15,881 live rows. Every named exhaustive query matched sequential
exact SQL. The rehearsal validates instrumentation and lifecycle paths.
It does not estimate the primary latency contrast.

- Release binary SHA-256: 61aaee53adc02d0e6ff3a98b042320e0c72c4a025a1f5b12ceb8b9f5cdc3722e.
- Engineering source slice SHA-256: 595b2c589426c6762c3c9bccfbe4fc84d7361421c3988fa6e3ceae45a2fc33a9.
- Expanded fixed trace and held-out query ID SHA-256: 2ba3211d8d4ee6de52833962523509ce0afb58ffcc8e52313136539637bcfadc. This hashes
  the integer schedules, using canonical JSON with sorted keys and no
  whitespace.
- First pair is locked-first. Request 8 AMD CPUs, 64 GiB RAM, 80 GiB
  of local SSD and 4 h. The full copied corpus occupies 14.48 GiB.
  Each arm loads up to 425,001 rows after the recovery marker. The
  prior larger MQ jobs fit under 64 GiB. Training uses two threads.
  A run that fails to drain or exceeds a resource gate stops that arm
  and is retained for diagnosis.

Report publication delay from the first observed ready sample to the
corresponding committed publication event, with observation coverage.
An unavailable sample is logged separately rather than counting as
an empty buffer. Restart delay begins at the recorded ready commit.
