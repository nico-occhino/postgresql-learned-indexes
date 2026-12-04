"""Exact integer arithmetic for Task 4.3 memory budget preparation.

This module does not measure B or F, submit jobs, or verify cgroup enforcement.
Inputs must come from separately validated immutable evidence before use.
"""
MIB = 1024 * 1024
FRACTIONS = ((1, 1), (1, 2), (1, 4))


def budget_table(base_bytes, footprint_bytes, *, shared_buffers_bytes):
    """Return ceil_MiB(B + fF), rejecting impossible or unmeasured inputs."""
    for name, value in (("base", base_bytes), ("footprint", footprint_bytes),
                        ("shared_buffers", shared_buffers_bytes)):
        if type(value) is not int or value <= 0:
            raise ValueError(f"{name} must be a positive measured byte count")
    if base_bytes < shared_buffers_bytes:
        raise ValueError("base does not include the fixed shared buffers")
    out = []
    for numerator, denominator in FRACTIONS:
        total_numerator = base_bytes * denominator + footprint_bytes * numerator
        divisor = denominator * MIB
        cap_mib = (total_numerator + divisor - 1) // divisor
        out.append({"fraction_numerator": numerator,
                    "fraction_denominator": denominator,
                    "budget_mib": cap_mib,
                    "budget_bytes": cap_mib * MIB})
    return out


def require_cgroup_limits(requested_bytes, memory_bytes, memsw_bytes):
    """Reject an unverified cgroup-v1 memory-plus-swap budget."""
    for value in (requested_bytes, memory_bytes, memsw_bytes):
        if type(value) is not int or value <= 0:
            raise ValueError("missing or invalid cgroup limit")
    if memory_bytes != requested_bytes or memsw_bytes != requested_bytes:
        raise ValueError("effective memory and memory-plus-swap caps must match")
    return True
