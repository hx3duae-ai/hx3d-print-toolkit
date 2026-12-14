import unittest

from hx3d_print_toolkit import assess_production_capacity, plan_production_batch


class TestProductionCapacity(unittest.TestCase):
    def test_meets_delivery_window(self):
        plan = plan_production_batch(
            requested_items=8, items_per_plate=4, print_hours_per_plate=3,
            printers_available=2,
        )
        report = assess_production_capacity(
            plan, target_working_days=1, working_hours_per_day=8,
        )
        self.assertTrue(report.target_met)
        self.assertEqual(report.utilization_percent, 37.5)
        self.assertEqual(report.remaining_capacity_hours, 5)

    def test_reports_deadline_shortfall(self):
        plan = plan_production_batch(
            requested_items=20, items_per_plate=2, print_hours_per_plate=5,
        )
        report = assess_production_capacity(
            plan, target_working_days=2, working_hours_per_day=4,
        )
        self.assertFalse(report.target_met)
        self.assertEqual(report.shortfall_hours, 42)

    def test_rejects_invalid_plan_and_capacity(self):
        with self.assertRaises(ValueError):
            assess_production_capacity(object(), target_working_days=1, working_hours_per_day=8)
        with self.assertRaises(ValueError):
            assess_production_capacity(
                plan_production_batch(requested_items=1, items_per_plate=1, print_hours_per_plate=1),
                target_working_days=0, working_hours_per_day=8,
            )


if __name__ == "__main__":
    unittest.main()
