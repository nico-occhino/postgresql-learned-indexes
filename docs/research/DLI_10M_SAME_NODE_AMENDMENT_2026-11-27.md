# 27 November 2026 amendment to the 10.12M PostgreSQL same-node protocol

The author authorized one same-node job with at most 48 h walltime if and
only if all six frozen R3 Insert-only windows pass independent validation
and the updated projection, derived from those windows, is ≤40 h. Keep
the same joined four-arm comparison and the 8-CPU, 192-GiB RAM and
400-GiB node-local scratch limits. All other jobs retain their 24 h limit.

The projection must include staging, per-arm builds, IVFFlat training,
HNSW memory/spill risk, exact audit, every scheduled sweep, evidence
validation and the protocol contingency. Include archive identities,
assumptions and remaining uncertainties. Unbounded costs are unresolved
resource gates. The original 27.46 h partial stress calculation omitted
several costs and cannot clear this gate. Check actual queue and node
eligibility before staging. One job only, without splitting the arms.

The base [pre-data protocol](PREREGISTRATION_DLI_10M_SAME_NODE.md) remains
the source for treatment, input and scientific design. No 10.12M data have
been collected for this comparison. Current disposition: hold.
