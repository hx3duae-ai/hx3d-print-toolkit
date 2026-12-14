import unittest

from hx3d_print_toolkit import DefectObservation, analyze_defect_pareto


class TestDefectPareto(unittest.TestCase):
    def test_aggregates_and_ranks_defects_by_occurrence(self):
        report = analyze_defect_pareto([
            DefectObservation("stringing", 6, 12),
            DefectObservation("Layer shift", 2, 80),
            DefectObservation("STRINGING", 4, 8),
        ])
        self.assertEqual(report.total_occurrences, 12)
        self.assertEqual(report.total_estimated_cost, 100)
        self.assertEqual(report.top_defect_code, "stringing")
        self.assertEqual(report.top_cost_defect_code, "Layer shift")
        self.assertEqual(report.categories[0].occurrences, 10)
        self.assertAlmostEqual(report.categories[0].occurrence_percent, 100 * 10 / 12)
        self.assertAlmostEqual(report.categories[0].cost_percent, 20)

    def test_zero_cost_and_zero_occurrences_are_safe(self):
        report = analyze_defect_pareto([DefectObservation("unknown", 0, 0)])
        self.assertIsNone(report.top_defect_code)
        self.assertIsNone(report.top_cost_defect_code)
        self.assertEqual(report.categories[0].cost_percent, 0)

    def test_rejects_negative_occurrences(self):
        with self.assertRaises(ValueError):
            analyze_defect_pareto([DefectObservation("crack", -1, 0)])


if __name__ == "__main__":
    unittest.main()
