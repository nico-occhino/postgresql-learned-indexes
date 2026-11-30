"""Regression coverage for resolution of the PBS process's memory controller."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from native.dli.experiments.scale_preflight import memory_group


class MemoryGroupTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def add_controller(self, version, limits, hierarchy_limit=None):
        kind = "cgroup2" if version == 2 else "cgroup"
        path = self.root / ("mount-" + kind)
        member = path / "job" / "backend"
        member.mkdir(parents=True)
        for target, value in zip((member, member.parent, path), limits):
            filename = "memory.max" if version == 2 else "memory.limit_in_bytes"
            (target / filename).write_text(str(value) + "\n")
        if hierarchy_limit is not None:
            (member / "memory.stat").write_text(f"hierarchical_memory_limit {hierarchy_limit}\n")
        options = "rw" if version == 2 else "rw,memory"
        with (self.root / "mountinfo").open("a") as mountinfo:
            mountinfo.write(f"50 49 0:25 /pbs {path} rw - {kind} {kind} {options}\n")
        return member

    def resolve(self, limit, memberships):
        (self.root / "cgroup").write_text(memberships)
        with contextlib.redirect_stdout(io.StringIO()):
            return memory_group(limit, self.root)

    def test_v2_effective_limit_is_on_parent(self):
        member = self.add_controller(2, ("max", 4096, "max"))
        self.assertEqual(self.resolve(4096, "0::/pbs/job/backend\n"), (2, member.parent))

    def test_hybrid_with_cap_only_on_v1(self):
        self.add_controller(2, ("max", "max", "max"))
        member = self.add_controller(1, (8192, 4096, 32768), hierarchy_limit=4096)
        memberships = "0::/pbs/job/backend\n5:memory:/pbs/job/backend\n"
        self.assertEqual(self.resolve(4096, memberships), (1, member.parent))

    def test_v1_rejects_unobserved_stricter_ancestor(self):
        self.add_controller(1, (8192, 4096, 32768), hierarchy_limit=2048)
        with self.assertRaisesRegex(RuntimeError, "effective memory-controller limit"):
            self.resolve(4096, "5:memory:/pbs/job/backend\n")

    def test_rejects_wrong_limit_and_unrelated_mount(self):
        self.add_controller(2, ("max", 4096, "max"))
        for limit, membership in ((2048, "/pbs/job/backend"), (4096, "/system/other")):
            with self.subTest(limit=limit, membership=membership):
                with self.assertRaisesRegex(RuntimeError, "effective memory-controller limit"):
                    self.resolve(limit, f"0::{membership}\n")
