"""Model decisions for geometric compaction of a pinned occupancy snapshot."""
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

from .compaction_plan import CompactionPlan, plan_drain


class RouterAction(str, Enum):
    TRAIN_EMPTY = "train_empty"
    REUSE = "reuse"
    RETRAIN_OCCUPIED = "retrain_occupied"


@dataclass(frozen=True)
class TemporalMerge:
    geometry: CompactionPlan
    buckets: int
    router_action: RouterAction
    vectors_to_assign: int
    planned_training_samples: int


def sample_size(population: int, buckets: int, threshold: int = 100_000) -> int:
    """The source raises the target to 40 examples per bucket at large fanout."""
    if min(population, buckets, threshold) <= 0 or population < buckets:
        raise ValueError("training requires at least one vector per bucket")
    return min(population, max(threshold, 40 * buckets))


def plan_temporal_merge(
    buffer_capacity: int,
    arity: int,
    buffer_points: int,
    level_points: Sequence[int],
    *,
    retrain_occupied: bool = False,
) -> TemporalMerge | None:
    """Plan E1 or E1R. This is logical work and excludes physical I/O."""
    geometry = plan_drain(buffer_capacity, arity, buffer_points, level_points)
    if geometry is None:
        return None
    buckets = geometry.target_capacity // buffer_capacity
    retained = geometry.target_existing_points
    if retained and not retrain_occupied:
        return TemporalMerge(
            geometry, buckets, RouterAction.REUSE, geometry.output_points - retained, 0
        )
    action = RouterAction.RETRAIN_OCCUPIED if retained else RouterAction.TRAIN_EMPTY
    return TemporalMerge(geometry, buckets, action, geometry.output_points,
                         sample_size(geometry.output_points, buckets))
