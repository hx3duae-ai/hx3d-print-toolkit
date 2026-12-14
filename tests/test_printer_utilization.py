import unittest

from hx3d_print_toolkit import PrinterUtilizationInput, analyze_printer_utilization


class TestPrinterUtilization(unittest.TestCase):
    def test_reports_utilization_energy_and_over_capacity(self):
        report = analyze_printer_utilization([
            PrinterUtilizationInput("P1", 160, 100, 10, 100, 0.30),
            PrinterUtilizationInput("P2", 160, 155, 10, 200, 0.30),
        ])
        self.assertAlmostEqual(report.total_productive_capacity_hours, 300)
        self.assertAlmostEqual(report.total_print_hours, 255)
        self.assertAlmostEqual(report.fleet_utilization_percent, 85)
        self.assertAlmostEqual(report.total_energy_kwh, 41)
        self.assertAlmostEqual(report.total_electricity_cost, 12.3)
        self.assertEqual(report.over_capacity_printers, 1)
        p2 = next(item for item in report.printers if item.printer_name == "P2")
        self.assertAlmostEqual(p2.capacity_overrun_hours, 5)
        self.assertTrue(p2.over_capacity)

    def test_zero_productive_capacity_uses_none_utilization(self):
        report = analyze_printer_utilization([
            PrinterUtilizationInput("Down", 8, 0, maintenance_downtime_hours=8),
        ])
        self.assertIsNone(report.printers[0].utilization_percent)
        self.assertEqual(report.printers[0].idle_hours, 0)

    def test_rejects_invalid_period_and_duplicate_names(self):
        with self.assertRaises(ValueError):
            analyze_printer_utilization([PrinterUtilizationInput("P", 8, 1, 9)])
        with self.assertRaises(ValueError):
            analyze_printer_utilization([
                PrinterUtilizationInput("P", 8, 1), PrinterUtilizationInput("p", 8, 1),
            ])


if __name__ == "__main__":
    unittest.main()
