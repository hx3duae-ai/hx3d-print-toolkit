import unittest

from hx3d_print_toolkit import (
    PrinterProfitabilityJob, PrinterProfitabilityProfile, compare_printer_profitability,
)


class TestPrinterProfitability(unittest.TestCase):
    def test_ranks_printers_by_profit_for_same_job(self):
        report = compare_printer_profitability(
            job=PrinterProfitabilityJob(
                revenue=100, print_hours=2, material_cost=20,
                labor_cost=10, other_costs=2, payment_fee_percent=2,
            ),
            printers=[
                PrinterProfitabilityProfile("Energy saver", 200, 0.30, 0.50),
                PrinterProfitabilityProfile("Power hungry", 500, 0.30, 1.00),
            ],
        )
        self.assertEqual(report.best_printer_name, "Energy saver")
        self.assertAlmostEqual(report.results[0].energy_kwh, 0.4)
        self.assertAlmostEqual(report.results[0].electricity_cost, 0.12)
        self.assertAlmostEqual(report.results[0].machine_cost, 1.0)
        self.assertAlmostEqual(report.results[0].profit, 64.88)
        self.assertAlmostEqual(report.results[1].profit, 63.7)

    def test_rejects_duplicate_printer_names(self):
        with self.assertRaises(ValueError):
            compare_printer_profitability(
                job=PrinterProfitabilityJob(10, 1, 1),
                printers=[PrinterProfitabilityProfile("A", 100, .2),
                          PrinterProfitabilityProfile("a", 200, .2)],
            )

    def test_rejects_zero_job_duration_and_bad_fee(self):
        with self.assertRaises(ValueError):
            compare_printer_profitability(
                job=PrinterProfitabilityJob(10, 0, 1),
                printers=[PrinterProfitabilityProfile("A", 100, .2)],
            )
        with self.assertRaises(ValueError):
            compare_printer_profitability(
                job=PrinterProfitabilityJob(10, 1, 1, payment_fee_percent=101),
                printers=[PrinterProfitabilityProfile("A", 100, .2)],
            )


if __name__ == "__main__":
    unittest.main()
