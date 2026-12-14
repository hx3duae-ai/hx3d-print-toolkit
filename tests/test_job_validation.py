import unittest

from hx3d_print_toolkit import (
    FilamentProfile, PrinterProfile, calculate_print_cost, validate_print_job,
)


class TestUnifiedPrintJobValidation(unittest.TestCase):
    def setUp(self):
        self.printer = PrinterProfile("P", "M", 0.4, 1.75, (220.0, 220.0), 250.0, "user")
        self.filament = FilamentProfile("PLA", "PLA", 1.75, (190.0, 220.0), (45.0, 65.0), 1.24, "user")

    def test_combines_profile_and_financial_checks(self):
        cost = calculate_print_cost(
            filament_grams=100, filament_price_per_kg=80, print_hours=2,
            printer_power_watts=100, electricity_price_per_kwh=0.3,
        )
        report = validate_print_job(
            printer=self.printer, filament=self.filament,
            nozzle_temperature_c=230,
            cost_assumptions={"tax_percent": 5, "tax_already_included": True},
            cost_report=cost,
        )
        self.assertEqual(report.status, "blocked")
        self.assertEqual(report.critical_count, 2)
        self.assertEqual(len(report.to_dict()["findings"]), 2)

    def test_warning_does_not_block(self):
        report = validate_print_job(
            printer=self.printer, layer_height_mm=0.5,
            cost_assumptions={"electricity_in_machine_rate": True, "printer_power_watts": 100},
        )
        self.assertEqual(report.status, "warning")
        self.assertFalse(report.blocks_calculation)

    def test_missing_inputs_are_not_reported_as_certified(self):
        report = validate_print_job()
        self.assertEqual(report.status, "passed")
        self.assertEqual(report.to_dict()["finding_count"], 0)
        self.assertEqual(report.configuration.to_dict()["finding_count"], 0)


if __name__ == "__main__":
    unittest.main()
