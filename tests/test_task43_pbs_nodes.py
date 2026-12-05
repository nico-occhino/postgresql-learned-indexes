import unittest
from native.dli.experiments.task43_pbs_nodes import allocation, model_from_lscpu, validate_models


class AllocationTests(unittest.TestCase):
    def test_equal_slots(self):
        self.assertEqual(allocation(("node-a\n" * 8) + ("node-b\n" * 8), 2),
                         {"node-a": 8, "node-b": 8})

    def test_reject_resource_or_hostname_errors(self):
        for text, n in [("a\na\nb\n", 2), ("a\n" * 9, 1),
                        ("a;bad\nb\n", 2), ("a\n", 2)]:
            with self.assertRaises(ValueError):
                allocation(text, n)

    def test_models(self):
        self.assertEqual(model_from_lscpu("Architecture: x86\nModel name: CPU X\n"), "CPU X")
        self.assertEqual(validate_models({"a": "CPU X", "b": "CPU Y"}),
                         {"a": "CPU X", "b": "CPU Y"})
        with self.assertRaises(ValueError):
            validate_models({"a": "CPU X", "b": ""})
        with self.assertRaises(ValueError):
            model_from_lscpu("Architecture: x86")


if __name__ == "__main__":
    unittest.main()
