import unittest

from hx3d_print_toolkit import FinishingStep, calculate_finishing_cost


class TestFinishingCost(unittest.TestCase):
    def test_calculates_batch_labor_and_consumables(self):
        report = calculate_finishing_cost(
            quantity=10,
            steps=[
                FinishingStep("Sanding", 2, 60, setup_minutes_per_batch=1,
                              consumables_per_unit=.5, consumables_per_batch=3),
            ],
        )
        self.assertAlmostEqual(report.total_labor_hours, 21 / 60)
        self.assertAlmostEqual(report.total_labor_cost, 21)
        self.assertAlmostEqual(report.total_consumables_cost, 8)
        self.assertAlmostEqual(report.total_cost, 29)
        self.assertAlmostEqual(report.cost_per_unit, 2.9)

    def test_rejects_duplicate_steps(self):
        with self.assertRaises(ValueError):
            calculate_finishing_cost(quantity=2, steps=[
                FinishingStep("Sanding", 1, 10), FinishingStep("sanding", 2, 10),
            ])


if __name__ == "__main__":
    unittest.main()
