import unittest

from hx3d_print_toolkit import assess_shift_capacity


class TestShiftCapacity(unittest.TestCase):
    def test_identifies_operator_capacity_as_bottleneck(self):
        report = assess_shift_capacity(
            days=5, shifts_per_day=2, hours_per_shift=8,
            break_minutes_per_shift=30, printers=2, operators=2,
            maintenance_hours_per_printer=5,
            demand_printer_hours=130, demand_operator_hours=160,
        )
        self.assertEqual(report.total_printer_hours, 140)
        self.assertEqual(report.total_operator_hours, 150)
        self.assertEqual(report.printer_capacity_shortfall_hours, 0)
        self.assertEqual(report.operator_capacity_shortfall_hours, 10)
        self.assertEqual(report.limiting_resource, "operators")
        self.assertFalse(report.feasible)

    def test_rejects_break_equal_to_full_shift(self):
        with self.assertRaises(ValueError):
            assess_shift_capacity(
                days=1, shifts_per_day=1, hours_per_shift=8,
                break_minutes_per_shift=480, printers=1, operators=1,
                demand_printer_hours=1, demand_operator_hours=1,
            )


if __name__ == "__main__":
    unittest.main()
