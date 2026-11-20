# DLI full-scale results status

The existing single-level buffered baseline is PBS job
25794264.pbs-m1.metacentrum.cz. Its immutable submission manifest identifies
source revision 8e576833afb378ae8dfab8c46fa75c9705c1bd4d and the pinned model.
The November 20, 2026 PBS check showed it still running on turin9 at
05:39:37 with 123,825,720 KiB of scheduler-reported memory. The buffered
exhaustive trace reported 3,162 learned buckets, 50,000 buffer entries,
10,120,191 scored entries and zero fallbacks. The last logged phase was
REINDEX. At that observation PBS had no terminal status and no complete
validated archive was available.

Acceptance requires terminal PBS state, exit 0, COMPLETE, checksum
verification and revalidation of the expected query, plan and event matrices
against the stored-halfvec oracle. The temporal campaign has no job ID or
measurements. Its submission depends on Gates A through E.
