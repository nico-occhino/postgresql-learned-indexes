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
