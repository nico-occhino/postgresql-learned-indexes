"""The grid-limit rule of the A13-PG protocol (section 5), on a fake index whose recall is set per grid point."""
import unittest
from unittest import mock

from tools import pg_a13


class Arm:
    def __init__(self, grid):
        self.arm, self.db = "e1", None
        self.cfg = dict(grid=grid, pilot=dict(target=0.90, after=3))


def run(grid, recall_by_point, queries=4):
    gold = [([], list(range(1, 31)))] * queries

    def reply(_db, _method, knob, _text):
        hits = round(30 * recall_by_point[knob])
        return dict(rows=[(i,) for i in range(1, hits + 1)] + [(1000 + i,) for i in range(30 - hits)])
    log = []
    with mock.patch.object(pg_a13, "coordinate", reply), mock.patch.object(pg_a13, "prepare", lambda db: None), \
            mock.patch.object(pg_a13, "literal", lambda v: ""):
        kept = pg_a13.pilot_grid(Arm(grid), 0, [None] * queries, gold, lambda name, row: log.append(row))
    return kept, log


class PilotRule(unittest.TestCase):
    grid = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]

    def test_stops_three_points_after_the_first_crossing(self):
        kept, log = run(self.grid, {k: (0.5 if k < 4 else 0.9) for k in self.grid})
        self.assertEqual(kept, [1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(len(log), 7)

    def test_a_later_dip_does_not_move_the_stop(self):
        kept, _ = run(self.grid, {1: 0.95, 2: 0.5, 3: 0.5, 4: 0.5, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1})
        self.assertEqual(kept, [1, 2, 3, 4])

    def test_no_crossing_keeps_the_whole_grid(self):
        kept, _ = run(self.grid, dict.fromkeys(self.grid, 0.8))
        self.assertEqual(kept, self.grid)

    def test_crossing_near_the_end_keeps_the_whole_grid(self):
        kept, _ = run(self.grid, {k: (0.95 if k >= 9 else 0.1) for k in self.grid})
        self.assertEqual(kept, self.grid)

    def test_exactly_the_target_counts_as_reached(self):
        kept, _ = run(self.grid, {k: (0.9 if k == 1 else 1.0) for k in self.grid}, queries=1)
        self.assertEqual(kept, [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
