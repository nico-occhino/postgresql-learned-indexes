"""Explicit draft Task 4.3 arms; an entry is not native runtime admission."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Arm:
    method: str
    extensions: tuple
    b_max: int | None = None
    routing: str | None = None
    side_relations: tuple = ()


ARMS = {
    'E1': Arm('dli', ('vector', 'lmi', 'dli')),
    'DLI-best': Arm('dli', ('vector', 'lmi', 'dli')),
    'IVFFlat': Arm('ivfflat', ('vector',)),
    'HNSW': Arm('hnsw', ('vector',)),
    'CLI': Arm('cli', ('vector', 'lmi', 'cli'), 500, 'mlp', ('cli_research.generations',)),
    'C-CLI': Arm('ccli', ('vector', 'lmi', 'cli'), 500, 'centroid', ('cli_research.generations',)),
}


def arm_spec(name):
    if name not in ARMS:
        raise ValueError('unknown experiment arm')
    return ARMS[name]
