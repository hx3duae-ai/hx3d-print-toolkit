
import unittest

from hx3d_print_toolkit import calculate_print_cost


class TestPrintCost(unittest.TestCase):

    def setUp(self):
        self.inputs = {
            "filament_grams": 100,
            "filament_price_per_kg": 80,
            "print_hours": 2,
            "printer_power_watts": 100,
            "electricity_price_per_kwh": 0.30,
            "labor_minutes": 30,
            "labor_rate_per_hour": 20,
            "other_costs": 2,
            "markup_percent": 10,
        }

    def test_calculates_all_costs(self):
        result = calculate_print_cost(**self.inputs)

        self.assertAlmostEqual(result.material_cost, 8.0)
        self.assertAlmostEqual(result.electricity_cost, 0.06)
        self.assertAlmostEqual(result.labor_cost, 10.0)
        self.assertAlmostEqual(result.other_costs, 2.0)
        self.assertAlmostEqual(result.subtotal, 20.06)
        self.assertAlmostEqual(result.markup_amount, 2.006)
        self.assertAlmostEqual(result.total, 22.066)

    def test_zero_values(self):
        zero_inputs = {
            key: 0 for key in self.inputs
        }
        result = calculate_print_cost(**zero_inputs)

        self.assertEqual(result.total, 0)

    def test_rejects_negative_values(self):
        for field in self.inputs:
            with self.subTest(field=field):
                invalid_inputs = self.inputs.copy()
                invalid_inputs[field] = -1

                with self.assertRaises(ValueError):
                    calculate_print_cost(**invalid_inputs)

    def test_rejects_boolean_values(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["filament_grams"] = True

        with self.assertRaises(ValueError):
            calculate_print_cost(**invalid_inputs)


if __name__ == "__main__":
    unittest.main()
