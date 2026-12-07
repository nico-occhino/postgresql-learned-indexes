# Q4(c) PostgreSQL router export

The exact original model bytes for six Shift snapshots are ready at
`~/work/postgresql-learned-indexes/results/q4-router-export-2026-11-27/`.
Run `sha256sum -c SHA256SUMS` from that directory before importing.
The Windows copy is `Research-Results/2026-11-27-q4-router-export`.
Both copies verified all 12 LMI1 files and the manifest.

## Identity and scope

The export reads the stopped private cluster from the original topology
replay at b706f84d2c446009b4feb502bd6a4c6c4f244e77. It rebuilds each active
level set from the archived publication ledger and checks it against the
snapshot capture and Phase 3 live-ID digest. It extracts the linked model
pages directly, checks page ownership, CRC32C, chain boundaries and
payload SHA-256 against the original publication. This preserves the
model fitted during that run. No retraining or database startup was needed.

| Schedule | Batch 10 levels | Batch 11 levels | Batch 12 levels |
|---|---|---|---|
| postgres_schedule (as run) | 2 | 1, 2 | 1, 3 |
| qdrant_schedule (PostgreSQL on Qdrant-aligned schedule) | 1, 2 | 1, 3 | 1, 2, 3 |

Snapshot live-ID SHA-256 values match between schedules. They hash
ascending 1-based live IDs as little-endian uint32.

| Batch | Live IDs | SHA-256 |
|---:|---:|---|
| 10 | 495,279 | b923ab3df16012eb97748b9bfb3db8d1444500d0e70261a170cb8050e80283f8 |
| 11 | 540,304 | 59bdedf5940bc07691555cd0cb4a12e0767634ee8611c559b3a37b2347c2191a |
| 12 | 585,330 | f7ee04bcb92a6ad6ae0bfedff489600b9f5d023c00fa77fe7fcd0361e8335c90 |

## Format and pins

Files begin with ASCII LMI1 followed by little-endian uint32 d, h, b.
Four contiguous row-major little-endian Float32 arrays follow in order
W1[h,d], bias1[h], W2[b,h], bias2[b]. The hidden layer uses ReLU. The
PostgreSQL routing input is pgvector cosine-normalized halfvec widened
to Float32. Use the same preprocessing and verify logits on an agreed
query before treating an import as numerically equivalent.

- `manifest.json` gives each schedule, snapshot generation, live digest,
  buffer population, level shape, payload size and exact model SHA-256.
  Manifest SHA-256 e3ca8b0e4d507a53308b350cfcc160852581f2c90dd367e3bace9be9f88110e7.
- Export SHA256SUMS digest 8219614e4cf8c084a80496fcbe792be820a1c0b0322ddec1c09d9d1187a39e74.
- Original replay manifest digest 51ef9f3446af4e20571cb9b69d2b5e1eed896fdb776d04a394d6c542321d10a9.
- Regenerated Phase 3 plan digest 20a8bb974d09ce7deab625952796703b1e51e8ee448851271a184e049e168ee2.
- Frozen PostgreSQL binary digest d12671f7fe2226f318474f65d1bd2190285f963600619293c7cf9c1bf5e32164.

[Exporter](../../../native/dli/experiments/export_q4_routers.py) · [Original replay](../r3_replication/DLI_SHIFT_TOPOLOGY_REPLAY.md)

## 28 November handoff verification

Both retained export copies passed the checksum manifest again. This
is the original export already published in
`c68a6062a6744a4f6ce093d065630253d48c7c19`. The Qdrant status file
explicitly acknowledges that Q4(c) is unblocked. It is pinned at
`5850fdbd44a1eb19ba61728e04b0cd19a07e7b84`, path
`research/dli/uniform/STATUS.md`, SHA-256
`d75e36963821b81493ed5ce375c0ba5f3c620a2b557aa64cf8eb13f6c4cf77ce`.
The peer acknowledgment establishes availability of the handoff.
Its router import and logit parity remain reciprocal checks.
