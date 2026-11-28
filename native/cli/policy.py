"""Deterministic CLI gate-one primitives, independent of storage and training."""

from collections.abc import Mapping, Sequence
import math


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


def copy_output_rows(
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


def dedrift_selection(allocated: Mapping[int, int], bucket_max: int) -> tuple[int, ...]:
    """Select stable IDs under the proposed thesis-based DEDRIFT convention."""
    if bucket_max <= 0 or any(bucket < 0 or size < 0 for bucket, size in allocated.items()):
        raise ValueError("bucket IDs and counts must be nonnegative and capacity positive")
    nonempty = sorted((size, bucket) for bucket, size in allocated.items() if size)
    if not nonempty:
        return ()

    k = min(len(nonempty), max(1, len(allocated) // 2))
    largest = sorted(nonempty, key=lambda entry: (-entry[0], entry[1]))[:k]
    # The numerator counts vectors, not buckets. Represent the median as
    # median_twice / 2 so even-cardinality inputs stay exact.
    median_twice = nonempty[(len(nonempty) - 1) // 2][0] + nonempty[len(nonempty) // 2][0]
    target = _ceil_div(2 * sum(size for size, _ in largest), median_twice)
    picked = {bucket for _, bucket in largest}
    smallest = [bucket for _, bucket in nonempty if bucket not in picked]
    picked.update(smallest[:max(0, target - k)])
    picked.update(bucket for size, bucket in nonempty if size > bucket_max)
    return tuple(sorted(picked))


def entropy_bits(logits: Sequence[float]) -> float:
    """Compute softmax entropy in bits without forming unshifted exponentials."""
    if not logits or any(not math.isfinite(value) for value in logits):
        raise ValueError("entropy requires finite, nonempty logits")
    maximum = max(logits)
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
