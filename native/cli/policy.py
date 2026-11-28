"""Deterministic CLI gate-one primitives, independent of storage and training."""

import math
from collections.abc import Mapping, Sequence


def _ceil_div(n: int, d: int) -> int:
    return (n + d - 1) // d


def initial_shape(population: int, bucket_max: int) -> tuple[int, int]:
    """Return the initial bucket and sample counts from equations 2.1 and 2.2."""
    if population <= 0 or bucket_max <= 0:
        raise ValueError("build population and maximum bucket size must be positive")
    buckets = max(2, (2 * population) // bucket_max)
    samples = min(population, (buckets * bucket_max) // 10)
    return buckets, samples


def split_shape(size: int, bucket_max: int) -> tuple[int, int]:
    """Return cluster and training-sample counts for one overflowing bucket."""
    if bucket_max <= 0 or size <= bucket_max:
        raise ValueError("a split requires a positive capacity and an overflowing bucket")
    clusters = _ceil_div(size, bucket_max)
    return clusters, min(size, 100 * clusters)


def recluster_shape(pooled: int, bucket_max: int) -> tuple[int, int]:
    """Return DEDRIFT cluster and sample counts for a nonempty selected pool."""
    if pooled <= 0 or bucket_max <= 0:
        raise ValueError("reclustering requires a positive pool and bucket capacity")
    clusters = _ceil_div(2 * pooled, bucket_max)
    # Unlike a split, the pooled sample uses one tenth of the target capacity.
    return clusters, min(pooled, (bucket_max * clusters) // 10)


def _copy_output_rows(
    weights: Sequence[Sequence[float]], bias: Sequence[float], parents: Sequence[int],
) -> tuple[tuple[tuple[float, ...], ...], tuple[float, ...]]:
    """Gather output rows for a new stable-ID map using the old row ordinals.

    A repeated parent copies the same row and bias into multiple outputs.
    Leaving a parent out removes it. The hidden layer is outside this operation.
    """
    if not weights or len(weights) != len(bias) or not parents:
        raise ValueError("old and new output layers must have valid positive shapes")
    width = len(weights[0])
    if not width or any(len(row) != width for row in weights):
        raise ValueError("weights must be a rectangular matrix")
    if any(not 0 <= parent < len(weights) for parent in parents):
        raise ValueError("output parent outside the old layer")
    return tuple(tuple(weights[i]) for i in parents), tuple(bias[i] for i in parents)


def grow_output(
    weights: Sequence[Sequence[float]], bias: Sequence[float], parent: int, copies: int,
) -> tuple[tuple[tuple[float, ...], ...], tuple[float, ...], tuple[int, ...]]:
    """Append copies of the parent's weights and bias, keeping all old IDs."""
    if not 0 <= parent < len(weights) or copies < 0:
        raise ValueError("invalid parent or output copy count")
    existing = tuple(range(len(weights)))
    new_weights, new_bias = _copy_output_rows(weights, bias, existing + (parent,) * copies)
    return new_weights, new_bias, tuple(range(len(weights), len(new_weights)))


def shrink_output(
    weights: Sequence[Sequence[float]], bias: Sequence[float], remove: Sequence[int],
) -> tuple[tuple[tuple[float, ...], ...], tuple[float, ...], tuple[int | None, ...]]:
    """Remove output rows and return the old-to-new map in old ID order."""
    removed = set(remove)
    if any(not 0 <= bucket < len(weights) for bucket in removed):
        raise ValueError("removed bucket outside the old layer")
    kept = tuple(bucket for bucket in range(len(weights)) if bucket not in removed)
    new_weights, new_bias = _copy_output_rows(weights, bias, kept)
    old_to_new: list[int | None] = [None] * len(weights)
    for new, old in enumerate(kept):
        old_to_new[old] = new
    return new_weights, new_bias, tuple(old_to_new)


def routing_accuracy_loss(stored: Sequence[int], argmax_new: Sequence[int]) -> float:
    """Return L_route for untouched points in one common bucket ID namespace."""
    if len(stored) != len(argmax_new):
        raise ValueError("stored and predicted assignments must describe the same points")
    if not stored:
        return 0.0
    matches = sum(old == new for old, new in zip(stored, argmax_new))
    return 1.0 - matches / len(stored)


def dedrift_selection(allocated: Mapping[int, int], bucket_max: int) -> tuple[int, ...]:
    """Select stable IDs in ascending order under shared spec v2 §0."""
    if bucket_max <= 0 or any(bucket < 0 or size < 0 for bucket, size in allocated.items()):
        raise ValueError("bucket IDs and counts must be nonnegative and capacity positive")
    nonempty = sorted((size, bucket) for bucket, size in allocated.items() if size)
    if not nonempty:
        return ()

    # For odd B, B/2 is a tie. Round up exactly when the floor is odd.
    half, remainder = divmod(len(allocated), 2)
    k = max(1, half + remainder * (half % 2))
    if len(nonempty) <= k:
        return ()
    largest = sorted(nonempty, key=lambda entry: (-entry[0], entry[1]))[:k]
    median = nonempty[(len(nonempty) - 1) // 2][0]
    target = min(len(allocated), max(k, _ceil_div(sum(size for size, _ in largest), median)))
    picked = {bucket for _, bucket in largest}
    smallest = [bucket for _, bucket in nonempty if bucket not in picked]
    picked.update(smallest[:target - k])
    picked.update(bucket for size, bucket in nonempty if size > bucket_max)
    return tuple(sorted(picked))


def entropy_bits(logits: Sequence[float]) -> float:
    """Compute softmax entropy in bits without forming unshifted exponentials."""
    if not logits or any(math.isnan(value) or value == math.inf for value in logits):
        raise ValueError("entropy requires valid, nonempty logits")
    maximum = max(logits)
    if maximum == -math.inf:
        raise ValueError("entropy is undefined when all logits are masked")
    shifted = [value - maximum for value in logits]
    weights = [math.exp(value) for value in shifted]
    normalizer = math.fsum(weights)
    # Ignore exp underflow, the limiting zero contribution to entropy.
    weighted = math.fsum(weight * value for weight, value in zip(weights, shifted) if weight)
    return (math.log(normalizer) - weighted / normalizer) / math.log(2.0)


def entropy_trigger(batch_bits: float | None, initial_bits: float) -> bool:
    """An empty insert batch has no entropy observation; the threshold is strict."""
    for value in (initial_bits, batch_bits):
        if value is not None and (not math.isfinite(value) or value < 0):
            raise ValueError("entropy must be finite and nonnegative")
    return batch_bits is not None and batch_bits > initial_bits + 0.3


def growth_trigger(allocated: int, last_recluster: int) -> bool:
    if allocated < 0 or last_recluster <= 0:
        raise ValueError("invalid allocated count or growth baseline")
    return allocated > 10 * last_recluster


def imbalance_trigger(allocated_sizes: Sequence[int]) -> bool:
    """CLI-I uses all allocated buckets, including empty ones, and exact products."""
    if any(type(size) is not int or size < 0 for size in allocated_sizes):
        raise ValueError("live counts must be nonnegative integers")
    live = sum(allocated_sizes)
    if not live:
        return False
    return max(allocated_sizes) * len(allocated_sizes) * 1000 >= 8000 * live


def replay_quotas(
    allocated: Mapping[int, int], affected: Sequence[int], numerator: int = 2, denominator: int = 100,
) -> dict[int, int]:
    """Allocate v3 replay over eligible stored buckets, with stable remainders."""
    if not 0 <= numerator <= denominator or denominator <= 0:
        raise ValueError("invalid replay fraction")
    if any(bucket < 0 or size < 0 for bucket, size in allocated.items()):
        raise ValueError("invalid live census")
    excluded = set(affected)
    eligible = {key: allocated[key] for key in sorted(allocated) if key not in excluded and allocated[key]}
    remaining = min(sum(allocated.values()) * numerator // denominator, sum(eligible.values()))
    quotas = dict.fromkeys(eligible, 0)
    while remaining:
        available = [key for key, capacity in eligible.items() if quotas[key] < capacity]
        each, extra = divmod(remaining, len(available))
        for i, key in enumerate(available):
            give = min(each + (i < extra), eligible[key] - quotas[key])
            quotas[key] += give
            remaining -= give
    return quotas
