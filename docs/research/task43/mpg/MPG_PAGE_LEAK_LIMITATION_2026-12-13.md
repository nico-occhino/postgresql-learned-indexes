# M-PG physical footprint and cap limitation, 13 December 2026

Post-release diagnostic for the 1M W1 batch-20 snapshots. Independent check pending.
The released F values, budgets, knobs, observations and conclusions remain unchanged.
The [A12 supplement](../A12_PG_FOOTPRINT_NOTE_2026-12-13.md) uses these same snapshots.

F sums file lengths in the stopped data directory excluding pg_wal. Each cell below
gives bytes and share of that arm's F. Reachable includes the metapage, active graph
and protected fallback. Reusable pages remain allocated and available to the pool.

| Component | E1 | DLI-best |
|---|---:|---:|
| F | 5,684,077,882 | 6,278,718,778 |
| Index main fork on disk | 3,991,494,656 (70.22%) | 4,586,135,552 (73.04%) |
| Reachable subtotal | 1,651,982,336 (29.06%) | 1,652,113,408 (26.31%) |
| ↳ Active including metapage | 1,643,773,952 (28.92%) | 1,643,905,024 (26.18%) |
| ↳ Protected fallback | 8,208,384 (0.14%) | 8,208,384 (0.13%) |
| Reusable | 696,598,528 (12.26%) | 1,289,355,264 (20.54%) |
| Pending retirement | 0 | 0 |
| Leaked | 1,642,913,792 (28.90%) | 1,644,666,880 (26.19%) |
| Outside index main fork | 1,692,583,226 (29.78%) | 1,692,583,226 (26.96%) |

At generation 201, both arms had 199,199 unreachable superseded buffer pages.
Stale hierarchy, directory and model pages added 1,352 for E1 and 1,566 for DLI-best.
These sums exhaust the respective unreachable counts of 200,551 and 200,765.
No learned posting pages were unaccounted for. Pages are 8,192 bytes.
F less leakage is 4,041,164,090 and 4,634,051,898 bytes respectively. These
remainders include the pool and other database files.

## Effect on the cap

The physical denominator gives both arms more headroom than a denominator excluding
leaked bytes. Holding B at 423,067,648 bytes, compare ceil_MiB(B + f × F) with
ceil_MiB(B + f × (F − leaked bytes)). Values are MiB in order f = 1, ½, ¼.

| Arm | Released | Arithmetic exclusion only | Extra headroom |
|---|---:|---:|---:|
| E1 | 5825 / 3114 / 1759 | 4258 / 2331 / 1367 | 1567 / 783 / 392 |
| DLI-best | 6392 / 3398 / 1901 | 4823 / 2614 / 1509 | 1569 / 784 / 392 |

Equal fractions of F need not impose equal pressure on reachable data. Unreachable
pages can enlarge the cap without being fetched by searches. The census cannot
determine residency, eviction, latency effects or rankings under different caps.
Recycling could alter allocation and pool sizes. No repaired-build outcome is inferred.
The [engineering fix](../../architecture/DLI_PAGE_LEAK_REMEASUREMENT_PROPOSAL_2026-12-07.md)
remains separate. All new studies retain sealed build 26336463.

## Unread share and effective cap, 13 December follow-up

For the fixed W1 query passes, the search path traverses neither leaked pages nor
the reusable posting pool. Count both as unread for this accounting. Reusable pages
can serve later writes. They are separate from the leak. Define U = F − leaked −
reusable, retaining all other files and protected fallback. This is a conservative
used-footprint proxy. Other pages can also go untouched. This calculation measures
neither physical reads nor cache residency.

| Arm | Unread bytes | Unread share of F | U (bytes) | Effective ½ | Effective ¼ |
|---|---:|---:|---:|---:|---:|
| E1 | 2,339,512,320 | 41.16% | 3,344,565,562 | 0.8498 | 0.4250 |
| DLI-best | 2,934,022,144 | 46.73% | 3,344,696,634 | 0.9388 | 0.4695 |

Effective fraction = (released whole-MiB cap in bytes − B) / U. The unrounded
approximation f × F / U gives 0.42487 and 0.46930 at ¼. HNSW and IVFFlat have
no corresponding slack from superseded DLI buffers or a reusable DLI posting pool
on insert-only W1. This says nothing about other cold pages in those controls.
The nominal fractions therefore expose the arms to different pressure even before
differences in access locality. The [proposed sensitivity](MPG_USED_FOOTPRINT_DRAFT_2026-12-13.md)
would change the cap alone. It leaves the released study intact.

## Reproduction

Use [the local script](../../../../tools/mpg_snapshot_census.sh) in fresh scratch
with arm e1 or dli_best, the archive from build job 26375533 or 26375534 respectively,
and sealed runtime.tar.gz and binaries.sha256. The script pins archive digests,
checks F, queries temporal_page_census in a read-only transaction on a private
extraction, checks segment hashes after shutdown and runs classify_dli_pages.py
offline on pristine copies. Original archives were only read. Compare the
[raw evidence](page-census-20261213/) for both arms. Reachable + reusable +
pending + leaked equals the main fork in each case.
