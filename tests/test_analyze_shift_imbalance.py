import unittest

from native.dli.experiments.analyze_shift_imbalance import analyze
from native.dli.experiments.r3_validation import LATE_BUDGETS
from native.dli.experiments.run_shift_imbalance import ARMS, WINDOWS


class TriggerWindowsTest(unittest.TestCase):
    def reports(self):
        recall = {"e1":.6,"e1r":.8,"trigger":.75}
        return [{
            "window":[first,last], "timed_rows":3*(last-first+1)*len(LATE_BUDGETS)*1032,
            "paired_recall_at_50k":{arm:[[recall[arm]]*1000]*(last-first+1) for arm in ARMS},
            "curves":[{"arm":arm,"batch":b} for arm in ARMS for b in range(first,last+1)],
            "trainer_wall_s":{"e1":3,"e1r":20,"trigger":9},
            "maintenance_s":{"e1":5,"e1r":22,"trigger":12}, "triggered_retrains":2, "census_decision_s":1,
        } for first,last in WINDOWS]

    def test_recovers_three_quarters_with_less_than_half_of_fit_time(self):
        result = analyze(self.reports())
        self.assertAlmostEqual(result["recovered_fraction"],.75)
        self.assertEqual(result["train_time_fraction"],.45)
        self.assertTrue(result["quality_criterion_pass"])
        self.assertEqual(result["trainer_wall_s"]["e1r"],20)

    def test_missing_window_cannot_emit_confirmatory_contrast(self):
        with self.assertRaisesRegex(ValueError,"each preregistered window"):
            analyze(self.reports()[:-1])
