"""Plan a geometric DLI buffer drain from a validated occupancy snapshot.

The caller must hold the maintenance lock and obtain occupancies from the
same generation that will be rebuilt. A plan is never a publication record.
"""
from dataclasses import dataclass
from typing import Sequence


MAX_BIGINT = (1 << 63) - 1


@dataclass(frozen=True)
class CompactionPlan:
    target_level: int
    source_levels: tuple[int, ...]
    buffer_points: int
    target_existing_points: int
    output_points: int
    target_capacity: int


def _count(name: str, value: int, minimum: int = 0) -> None:
    if type(value) is not int or not minimum <= value <= MAX_BIGINT:
        raise ValueError(f"{name} must be an integer in [{minimum}, {MAX_BIGINT}]")


def _grow_capacity(capacity: int, arity: int) -> int:
    if capacity > MAX_BIGINT // arity:
        raise OverflowError("learned level capacity exceeds PostgreSQL bigint")
    return capacity * arity


def plan_drain(
    buffer_capacity: int,
    arity: int,
    buffer_points: int,
    level_points: Sequence[int],
) -> CompactionPlan | None:
    """Select the first target with room for the buffer and all lower levels.

    The first element of level_points is level 1. The chosen target's
    existing rows are part of the new build, even when no lower level is
    consumed. Levels above the target remain active.
    """
    _count("buffer_capacity", buffer_capacity, 1)
    _count("arity", arity, 2)
    _count("buffer_points", buffer_points)
    occupancy = tuple(level_points)
    capacity = buffer_capacity
    for level, points in enumerate(occupancy, start=1):
        _count(f"level {level} occupancy", points)
        capacity = _grow_capacity(capacity, arity)
        if points > capacity:
            raise ValueError(f"level {level} has {points} points for capacity {capacity}")
    if buffer_points < buffer_capacity:
        return None

    incoming = buffer_points
    capacity = buffer_capacity
    level = 1
    while True:
        capacity = _grow_capacity(capacity, arity)
        existing = occupancy[level - 1] if level <= len(occupancy) else 0
        if incoming <= capacity - existing:
            return CompactionPlan(
                target_level=level,
                source_levels=tuple(range(1, level)),
                buffer_points=buffer_points,
                target_existing_points=existing,
                output_points=incoming + existing,
                target_capacity=capacity,
            )
        if existing > MAX_BIGINT - incoming:
            raise OverflowError("compaction occupancy exceeds PostgreSQL bigint")
        incoming += existing
        level += 1
