import math
import unittest

from hx3d_print_toolkit import (
    FilamentSpoolBreakdown,
    calculate_filament_spool_usage,
)


class TestFilamentSpoolUsage(unittest.TestCase):

    def test_calculates_used_and_remaining_filament_value(self):
        result = calculate_filament_spool_usage(
            spool_cost=80,
            spool_net_weight_grams=1000,
            filament_used_grams=125,
        )

        self.assertIsInstance(result, FilamentSpoolBreakdown)
        self.assertAlmostEqual(result.cost_per_gram, 0.08)
        self.assertAlmostEqual(result.used_material_cost, 10)
        self.assertAlmostEqual(result.filament_remaining_grams, 875)
        self.assertAlmostEqual(result.remaining_material_value, 70)
        self.assertAlmostEqual(result.used_percent, 12.5)
        self.assertAlmostEqual(result.remaining_percent, 87.5)

    def test_calculates_empty_spool(self):
        result = calculate_filament_spool_usage(
            spool_cost=80,
            spool_net_weight_grams=1000,
            filament_used_grams=1000,
        )

        self.assertEqual(result.filament_remaining_grams, 0)
        self.assertEqual(result.remaining_material_value, 0)
        self.assertEqual(result.used_percent, 100)
        self.assertEqual(result.remaining_percent, 0)

    def test_calculates_unused_spool(self):
        result = calculate_filament_spool_usage(
            spool_cost=80,
            spool_net_weight_grams=1000,
            filament_used_grams=0,
        )

        self.assertEqual(result.used_material_cost, 0)
        self.assertEqual(result.filament_remaining_grams, 1000)
        self.assertEqual(result.remaining_material_value, 80)
        self.assertEqual(result.used_percent, 0)
        self.assertEqual(result.remaining_percent, 100)

    def test_rejects_zero_spool_weight(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            calculate_filament_spool_usage(
                spool_cost=80,
                spool_net_weight_grams=0,
                filament_used_grams=100,
            )

    def test_rejects_usage_above_spool_weight(self):
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            calculate_filament_spool_usage(
                spool_cost=80,
                spool_net_weight_grams=1000,
                filament_used_grams=1001,
            )

    def test_rejects_invalid_numeric_inputs(self):
        for value in (-1, True, math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    calculate_filament_spool_usage(
                        spool_cost=value,
                        spool_net_weight_grams=1000,
                        filament_used_grams=100,
                    )

    def test_rejects_cost_per_gram_overflow(self):
        with self.assertRaisesRegex(ValueError, "cost_per_gram"):
            calculate_filament_spool_usage(
                spool_cost=1e308,
                spool_net_weight_grams=1e-308,
                filament_used_grams=0,
            )


if __name__ == "__main__":
    unittest.main()
