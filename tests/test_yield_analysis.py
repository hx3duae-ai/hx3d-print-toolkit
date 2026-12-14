import unittest

from hx3d_print_toolkit import analyze_production_yield


class TestProductionYield(unittest.TestCase):
    def test_calculates_first_pass_final_yield_and_loss_cost(self):
        report = analyze_production_yield(
            units_started=100, first_pass_good_units=85,
            reworked_good_units=10, scrapped_units=5,
            rework_cost_per_unit=2, scrap_cost_per_unit=4,
        )
        self.assertEqual(report.unclassified_units, 0)
        self.assertEqual(report.final_good_units, 95)
        self.assertEqual(report.first_pass_yield_percent, 85)
        self.assertEqual(report.final_yield_percent, 95)
        self.assertEqual(report.scrap_rate_percent, 5)
        self.assertEqual(report.rework_rate_percent, 10)
        self.assertEqual(report.total_quality_loss_cost, 40)

    def test_allows_unclassified_output_without_inventing_status(self):
        report = analyze_production_yield(
            units_started=10, first_pass_good_units=7,
            reworked_good_units=1, scrapped_units=1,
        )
        self.assertEqual(report.unclassified_units, 1)

    def test_rejects_outcome_counts_above_started(self):
        with self.assertRaises(ValueError):
            analyze_production_yield(
                units_started=10, first_pass_good_units=9,
                reworked_good_units=2, scrapped_units=0,
            )


if __name__ == "__main__":
    unittest.main()
