# M-PG used-footprint independent check request, 15 December

Use MPG_USED_FOOTPRINT_2026-12-13.md including its warm-pass read-volume addendum.
Primary analysis completed using the committed tools/pg_mpg_used.py.
Input list at BRNO/pg-mpg-analysis-20261215/output/mpg-used_inputs.json is pinned
in analysis-commitments-20261215/OUTPUT_SHA256SUMS. The original released manifest
hash is 510f7f946b2a4e7d5d1cecbd2e61df6b4078c6a1d2537c7708184feb7468e3c5.
The four USED archives have manifest hashes
7e617393fcc66ea903dbb15c9c36820a4abd368f0d8a48460582e95a752afda9 (26505456),
78e70c60b60be45b75b37b99e8d6588a4245532314fc13d898f8ac53fdc3ada8 (26505457),
dbab0fe7ad31a4564cc53a5f31a492efb2415374b12e31e8f9d96ba7aee48b97 (26505459),
80a1d9396973395ecbf872e50d54f9031d8c9dc60f13201fe91070fe7757d15a (26505460).
Check cgroups, exact snapshots, fixed knobs, answers, census hashes, all three
passes and bytes read over U on warm passes separately. U is a proxy. The cap
correction preserves leak-related file layout and cannot identify readahead blocks.
Independent capacity for this addition still needs confirmation. No significance tests.

Commit your analyzer and output hashes before opening primary outputs. Exchange
only raw-input paths, hashes and status until both commitments exist. Require
identical keys and flags and 1e-9 relative numerical agreement. No release on
disagreement. The primary output hashes are recorded in
analysis-commitments-20261215/OUTPUT_SHA256SUMS, without result values.

Storage aliases are account-relative and contain no usernames. Resolve BRNO to
the brno2 account project directory, USED to the plzen1 mpg-used-20261213
directory, and A10 to the pinned original evidence root.

**Closed, 15 December 2026: agreed and released as descriptive.** [MPG_USED_FOOTPRINT_RESULTS.md](MPG_USED_FOOTPRINT_RESULTS.md)
