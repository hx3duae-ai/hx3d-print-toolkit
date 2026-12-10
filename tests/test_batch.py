import unittest

from hx3d_print_toolkit import plan_production_batch


class TestBatchPlanning(unittest.TestCase):
    def test_calculates_plates_and_parallel_cycles(self):
        result = plan_production_batch(
            requested_items=25,
            items_per_plate=4,
            print_hours_per_plate=3,
            printers_available=2,
            setup_hours_per_cycle=0.5,
        )
        self.assertEqual(result.plates_required, 7)
        self.assertEqual(result.parallel_cycles, 4)
        self.assertAlmostEqual(result.total_estimated_hours, 14)

    def test_adds_failure_reserve_before_rounding(self):
        result = plan_production_batch(
            requested_items=10,
            items_per_plate=4,
            print_hours_per_plate=2,
            failure_reserve_percent=20,
        )
        self.assertEqual(result.planned_items_with_reserve, 12)
        self.assertEqual(result.plates_required, 3)

    def test_estimates_working_days_when_requested(self):
        result = plan_production_batch(
            requested_items=4,
            items_per_plate=2,
            print_hours_per_plate=5,
            working_hours_per_day=8,
        )
        self.assertAlmostEqual(result.estimated_working_days, 1.25)

    def test_zero_requested_items_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "positive integer"):
            plan_production_batch(
                requested_items=0,
                items_per_plate=1,
                print_hours_per_plate=1,
            )

    def test_rejects_invalid_reserve_and_duration(self):
        for reserve in (-1, 1001):
            with self.subTest(reserve=reserve):
                with self.assertRaises(ValueError):
                    plan_production_batch(
                        requested_items=1,
                        items_per_plate=1,
                        print_hours_per_plate=1,
                        failure_reserve_percent=reserve,
                    )
        with self.assertRaises(ValueError):
            plan_production_batch(
                requested_items=1,
                items_per_plate=1,
                print_hours_per_plate=float("inf"),
            )

    def test_rejects_unrepresentable_item_count(self):
        with self.assertRaisesRegex(ValueError, "planned item count"):
            plan_production_batch(
                requested_items=10**400,
                items_per_plate=1,
                print_hours_per_plate=1,
            )

    def test_json_friendly_report(self):
        result = plan_production_batch(
            requested_items=1,
            items_per_plate=1,
            print_hours_per_plate=1,
        ).to_dict()
        self.assertIn("parallel_cycles", result)


if __name__ == "__main__":
    unittest.main()
