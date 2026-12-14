import unittest

from hx3d_print_toolkit import PrinterCostProfile, compare_gcode_costs


class TestPrinterCostComparison(unittest.TestCase):
    def setUp(self):
        self.gcode = "M83\nG1 E10\n;TIME:3600\n"

    def test_ranks_printers_by_customer_total(self):
        result = compare_gcode_costs(
            self.gcode,
            printers=[
                PrinterCostProfile("Power hungry", 300, 0.5, 80, 1.24),
                PrinterCostProfile("Efficient", 80, 0.3, 80, 1.24),
                PrinterCostProfile("Middle", 150, 0.3, 80, 1.24),
            ],
        )
        self.assertEqual(
            [item.printer_name for item in result.items],
            ["Efficient", "Middle", "Power hungry"],
        )
        self.assertEqual([item.rank for item in result.items], [1, 2, 3])
        self.assertAlmostEqual(result.items[0].difference_from_cheapest, 0)
        self.assertAlmostEqual(result.items[-1].savings_vs_most_expensive, 0)
        self.assertEqual(result.cheapest_printer, "Efficient")

    def test_supports_printer_specific_time_and_machine_cost(self):
        result = compare_gcode_costs(
            self.gcode,
            printers=[
                PrinterCostProfile("A", 100, 0.3, 80, 1.24, print_hours=2,
                                   machine_cost_per_hour=1),
                PrinterCostProfile("B", 100, 0.3, 80, 1.24, print_hours=1,
                                   machine_cost_per_hour=0),
            ],
        )
        self.assertEqual(result.cheapest_printer, "B")
        self.assertAlmostEqual(result.items[0].report.cost.machine_cost, 0)

    def test_returns_json_friendly_comparison(self):
        result = compare_gcode_costs(
            self.gcode,
            printers=[
                PrinterCostProfile("A", 100, 0.3, 80, 1.24),
                PrinterCostProfile("B", 200, 0.3, 80, 1.24),
            ],
        ).to_dict()
        self.assertEqual(result["cheapest_printer"], "A")
        self.assertEqual(len(result["items"]), 2)
        self.assertIn("report", result["items"][0])

    def test_requires_at_least_two_profiles(self):
        with self.assertRaisesRegex(ValueError, "between 2 and 100"):
            compare_gcode_costs(
                self.gcode,
                printers=[PrinterCostProfile("A", 100, 0.3, 80, 1.24)],
            )

    def test_rejects_duplicate_names_case_insensitively(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            compare_gcode_costs(
                self.gcode,
                printers=[
                    PrinterCostProfile("Printer A", 100, 0.3, 80, 1.24),
                    PrinterCostProfile("printer a", 100, 0.3, 80, 1.24),
                ],
            )

    def test_rejects_invalid_profile_type(self):
        with self.assertRaisesRegex(ValueError, "PrinterCostProfile"):
            compare_gcode_costs(self.gcode, printers=["A", "B"])

    def test_uses_profile_material_density_and_waste(self):
        result = compare_gcode_costs(
            self.gcode,
            printers=[
                PrinterCostProfile("PLA", 100, 0.3, 80, 1.24),
                PrinterCostProfile("Dense", 100, 0.3, 80, 1.8,
                                   filament_waste_percent=10),
            ],
        )
        self.assertGreater(
            result.items[-1].report.cost.total_filament_grams,
            result.items[0].report.cost.total_filament_grams,
        )


if __name__ == "__main__":
    unittest.main()
