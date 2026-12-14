import unittest

from hx3d_print_toolkit import PrinterOwnershipProfile, compare_printer_ownership_costs


class TestPrinterOwnership(unittest.TestCase):
    def test_compares_ownership_cost_per_print_hour(self):
        report = compare_printer_ownership_costs([
            PrinterOwnershipProfile("A", 2000, 500, 2, 100, 500, 100, .30, 50),
            PrinterOwnershipProfile("B", 2500, 800, 2, 50, 500, 150, .30, 0),
        ], currency_code="AED")
        self.assertEqual(report.lowest_cost_printer, "A")
        self.assertAlmostEqual(report.results[0].total_ownership_cost, 1830)
        self.assertAlmostEqual(report.results[0].cost_per_print_hour, 1.83)
        self.assertEqual(report.currency_code, "AED")

    def test_zero_print_hours_has_no_hourly_cost(self):
        report = compare_printer_ownership_costs([
            PrinterOwnershipProfile("Idle", 1000, 100, 1, 0, 0, 100, .3),
        ])
        self.assertIsNone(report.results[0].cost_per_print_hour)

    def test_rejects_resale_above_purchase(self):
        with self.assertRaises(ValueError):
            compare_printer_ownership_costs([
                PrinterOwnershipProfile("A", 1000, 1200, 1, 0, 1, 100, .3),
            ])


if __name__ == "__main__":
    unittest.main()
