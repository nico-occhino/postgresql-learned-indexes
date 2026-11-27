# Shared filtered-search fixture, Q7

Frozen 27 November 2026 before either engine runs the shared fixture. The
earlier PostgreSQL and Qdrant filtering studies remain exploratory.

## Input and predicate

Use the SISAP23 corpus of 10,120,191 × 768 little-endian IEEE binary16 vectors
in canonical row order, SHA-256
f5868d6e002a6e73aea47491ee040a70a151406fe9e4552292428e2bfe0616e5.
Take zero-based rows [2,600,000, 2,660,000), without shuffling. Give them
local IDs 1 through 60,000 in row order. This 92,160,000-byte slice has
SHA-256 c1f24a8d139ea197c87a06c8b3d184f6ab6248081b013ebce5eb6085772ada0d.

Assign a unique integer predicate column, filter_rank. Sort the local IDs by
(SplitMix64(id + 20261127), id) in ascending unsigned order. Assign rank 1
to the first ID. All operations below use unsigned 64-bit arithmetic,
discarding overflow. Shift right logically.

```text
x = id + 20261127 + 0x9E3779B97F4A7C15
x = (x XOR (x >> 30)) * 0xBF58476D1CE4E5B9
x = (x XOR (x >> 27)) * 0x94D049BB133111EB
key = x XOR (x >> 31)
```

First five ranked IDs are 23712, 11434, 46242, 30672 and 28694. Serialize
filter_rank by ascending local ID as little-endian uint32. Its SHA-256 is
3f0c875cd0fee5d8e4ff70861a418cd8c57ed7125d6720e58e84facada399ea5.
The only predicates are filter_rank ≤ 60, 600, 6,000 and 30,000, giving
exactly 0.1%, 1%, 10% and 50% selectivity. Set the predicate value before
index ingestion. Record whether the engine uses a predicate index to
enumerate matching IDs.

Queries are the next 32 corpus rows [2,660,000, 2,660,032), numbered 0–31.
Raw 49,152-byte query slice SHA-256 is
fb72bd7fa7de94ba87f75b82002e0f332f0e6ef33e8a4b786886d5775ccdb43f.
Use all queries in original order for every strategy and predicate. Widen
binary16 input to Float32 losslessly if required by the engine's API. Record
any engine conversion or normalization. Retain separate source hashes.

## Search, ground truth and reporting

Use cosine distance and k = 30. Compute each engine's gold by enumerating
every qualifying live row over that engine's stored representation with
its exact cosine scorer and query preprocessing. Rank ascending by distance,
then ascending local ID for exact ties. Record the raw exact rank-30/31
boundary and identify exact score ties. A cross-engine gold overlap summary
is descriptive, because representations and scorers can differ.

For each query and strategy retain the qualifying count, returned IDs, gold
IDs, Recall@30, underfill (30 minus distinct qualifying returned IDs),
actual scored-vector work and named operator or plan evidence. Reject
duplicates and nonqualifying IDs. Count every distance evaluation including
restarts, reranks and fallback rescoring. Report approximate and fallback
work separately. An engine unable to observe actual scored work records
it as unavailable. Report heap visits and payload enumeration separately
from vector work. Preserve work–recall curves and report R@30 at a nominal
50K budget if measured and work at mean R@30 = 0.90 only inside measured
brackets. Mark upper bounds and unattained targets explicitly. Compare
latency only within an engine and run. Publish the protocol, input digests,
settings, stored-representation gold and trace data together.
