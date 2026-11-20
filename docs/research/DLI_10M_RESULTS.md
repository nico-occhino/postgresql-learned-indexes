# DLI full-scale results status

The existing single-level buffered baseline is PBS job
25794264.pbs-m1.metacentrum.cz. Its immutable submission manifest identifies
source revision 8e576833afb378ae8dfab8c46fa75c9705c1bd4d and the pinned model.
The live PBS check on November 20, 2026 reported running on turin9 after
04:39:44 with 102051756 KiB of scheduler-reported memory. The log showed
10,070,191 bootstrap rows, 50,000 suffix rows and 140 queries loaded, the initial
index build completed, and the bootstrap exact measurements started. No exit status or result archive was
available at that observation.

Acceptance requires terminal PBS state, exit 0, COMPLETE, checksum
verification and revalidation of the expected query, plan and event matrices
against the stored-halfvec oracle. The temporal campaign has no job ID or
measurements. Its submission depends on Gates A through E.
