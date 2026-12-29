import math
import unittest

from hx3d_print_toolkit import (
    CostBreakdown,
    calculate_machine_hourly_cost,
    calculate_print_cost,
)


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
            "machine_cost_per_hour": 0,
            "filament_waste_percent": 0,
            "tax_percent": 0,
            "additional_material_cost": 0,
        }

    def test_calculates_machine_hourly_cost(self):
        result = calculate_machine_hourly_cost(
            printer_purchase_cost=2000,
            expected_lifetime_hours=4000,
            residual_value=0,
            maintenance_cost_per_hour=0.25,
        )

        self.assertAlmostEqual(result, 0.75)

    def test_rejects_zero_machine_lifetime(self):
        with self.assertRaisesRegex(ValueError, "greater than zero"):
            calculate_machine_hourly_cost(
                printer_purchase_cost=2000,
                expected_lifetime_hours=0,
            )

    def test_rejects_residual_value_above_purchase_cost(self):
        with self.assertRaisesRegex(ValueError, "cannot exceed"):
            calculate_machine_hourly_cost(
                printer_purchase_cost=2000,
                expected_lifetime_hours=4000,
                residual_value=2500,
            )

    def test_rejects_machine_depreciation_overflow(self):
        with self.assertRaisesRegex(ValueError, "depreciation_cost_per_hour"):
            calculate_machine_hourly_cost(
                printer_purchase_cost=1e308,
                expected_lifetime_hours=1e-308,
            )

    def test_rejects_invalid_machine_hourly_cost_inputs(self):
        with self.assertRaises(ValueError):
            calculate_machine_hourly_cost(
                printer_purchase_cost=True,
                expected_lifetime_hours=4000,
            )
        with self.assertRaises(ValueError):
            calculate_machine_hourly_cost(
                printer_purchase_cost=2000,
                expected_lifetime_hours=4000,
                maintenance_cost_per_hour=math.nan,
            )

    def test_calculates_all_costs(self):
        result = calculate_print_cost(**self.inputs)

        self.assertAlmostEqual(result.material_cost, 8.0)
        self.assertAlmostEqual(result.electricity_cost, 0.06)
        self.assertAlmostEqual(result.labor_cost, 10.0)
        self.assertAlmostEqual(result.machine_cost, 0.0)
        self.assertAlmostEqual(result.other_costs, 2.0)
        self.assertAlmostEqual(result.subtotal, 20.06)
        self.assertAlmostEqual(result.markup_amount, 2.006)
        self.assertAlmostEqual(result.total, 22.066)
        self.assertEqual(result.quantity, 1)
        self.assertAlmostEqual(result.cost_per_item, 22.066)
        self.assertEqual(result.profit_margin_amount, 0.0)

    def test_measured_energy_overrides_watts_estimate(self):
        result = calculate_print_cost(**self.inputs, measured_energy_kwh=0.75)
        self.assertEqual(result.energy_kwh, 0.75)
        self.assertAlmostEqual(result.electricity_cost, 0.225)
        self.assertEqual(result.energy_source, "measured")
        self.assertEqual(result.to_dict()["energy_source"], "measured")

    def test_estimated_energy_is_labelled(self):
        result = calculate_print_cost(**self.inputs)
        self.assertEqual(result.energy_source, "estimated")

    def test_rejects_invalid_measured_energy(self):
        for value in (-1, True, math.nan, math.inf, "0.2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                calculate_print_cost(**self.inputs, measured_energy_kwh=value)

    def test_zero_values(self):
        zero_inputs = {key: 0 for key in self.inputs}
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

    def test_rejects_non_finite_values(self):
        for field in self.inputs:
            for invalid_value in (math.nan, math.inf, -math.inf):
                with self.subTest(field=field, value=invalid_value):
                    invalid_inputs = self.inputs.copy()
                    invalid_inputs[field] = invalid_value

                    with self.assertRaises(ValueError):
                        calculate_print_cost(**invalid_inputs)

    def test_rejects_integers_too_large_to_convert(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["filament_grams"] = 10 ** 10000

        with self.assertRaises(ValueError):
            calculate_print_cost(**invalid_inputs)

    def test_rejects_material_cost_overflow(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["filament_grams"] = 1e308
        invalid_inputs["filament_price_per_kg"] = 1e308

        with self.assertRaisesRegex(ValueError, "material_cost"):
            calculate_print_cost(**invalid_inputs)

    def test_rejects_electricity_cost_overflow(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["printer_power_watts"] = 1e308
        invalid_inputs["print_hours"] = 1e308

        with self.assertRaisesRegex(ValueError, "energy_kwh"):
            calculate_print_cost(**invalid_inputs)

    def test_rejects_labor_cost_overflow(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["labor_minutes"] = 1e308
        invalid_inputs["labor_rate_per_hour"] = 1e308

        with self.assertRaisesRegex(ValueError, "labor_cost"):
            calculate_print_cost(**invalid_inputs)

    def test_rejects_subtotal_overflow(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["filament_grams"] = 1000
        invalid_inputs["filament_price_per_kg"] = 1e308
        invalid_inputs["other_costs"] = 1e308

        with self.assertRaisesRegex(ValueError, "subtotal"):
            calculate_print_cost(**invalid_inputs)

    def test_rejects_markup_overflow(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["other_costs"] = 1e308
        invalid_inputs["markup_percent"] = 1000

        with self.assertRaisesRegex(ValueError, "markup_amount"):
            calculate_print_cost(**invalid_inputs)

    def test_rejects_total_overflow(self):
        invalid_inputs = self.inputs.copy()
        invalid_inputs["other_costs"] = 1e308
        invalid_inputs["markup_percent"] = 100

        with self.assertRaisesRegex(ValueError, "total"):
            calculate_print_cost(**invalid_inputs)

    def test_uses_fsum_for_more_accurate_subtotal(self):
        precise_inputs = self.inputs.copy()
        precise_inputs.update({
            "filament_grams": 1000,
            "filament_price_per_kg": 1e16,
            "print_hours": 0.5,
            "printer_power_watts": 1000,
            "electricity_price_per_kwh": 1,
            "labor_minutes": 60,
            "labor_rate_per_hour": 0.5,
            "other_costs": 1.0,
            "markup_percent": 0,
        })

        result = calculate_print_cost(**precise_inputs)

        self.assertEqual(
            result.subtotal,
            math.fsum((1e16, 0.5, 0.5, 1.0)),
        )
        self.assertEqual(result.subtotal, 1e16 + 2)

    def test_adds_machine_cost_and_calculates_unit_cost(self):
        inputs = self.inputs.copy()
        inputs["machine_cost_per_hour"] = 3
        inputs["quantity"] = 2

        result = calculate_print_cost(**inputs)

        self.assertAlmostEqual(result.machine_cost, 6.0)
        self.assertAlmostEqual(result.subtotal, 26.06)
        self.assertAlmostEqual(result.markup_amount, 2.606)
        self.assertAlmostEqual(result.total, 28.666)
        self.assertEqual(result.quantity, 2)
        self.assertAlmostEqual(result.cost_per_item, 14.333)

    def test_rejects_machine_cost_overflow(self):
        inputs = self.inputs.copy()
        inputs["print_hours"] = 1e308
        inputs["machine_cost_per_hour"] = 1e308

        with self.assertRaisesRegex(ValueError, "machine_cost"):
            calculate_print_cost(**inputs)

    def test_calculates_target_profit_margin(self):
        inputs = self.inputs.copy()
        inputs["markup_percent"] = 0
        result = calculate_print_cost(**inputs, profit_margin_percent=20)

        self.assertAlmostEqual(result.subtotal, 20.06)
        self.assertEqual(result.markup_amount, 0.0)
        self.assertAlmostEqual(result.total, 25.075)
        self.assertAlmostEqual(result.profit_margin_amount, 5.015)

    def test_rejects_non_finite_or_negative_profit_margin(self):
        for value in (-1, math.nan, math.inf, -math.inf):
            with self.subTest(profit_margin_percent=value):
                with self.assertRaises(ValueError):
                    calculate_print_cost(
                        **self.inputs, profit_margin_percent=value
                    )

    def test_rejects_profit_margin_of_100_percent_or_more(self):
        inputs = self.inputs.copy()
        inputs["markup_percent"] = 0
        for value in (100, 100.1):
            with self.subTest(profit_margin_percent=value):
                with self.assertRaisesRegex(ValueError, "less than 100"):
                    calculate_print_cost(
                        **inputs, profit_margin_percent=value
                    )

    def test_rejects_using_markup_and_profit_margin_together(self):
        inputs = self.inputs.copy()
        inputs["markup_percent"] = 10
        with self.assertRaisesRegex(ValueError, "Choose either"):
            calculate_print_cost(**inputs, profit_margin_percent=20)

    def test_rejects_profit_margin_total_overflow(self):
        inputs = self.inputs.copy()
        inputs["other_costs"] = 1e308
        inputs["markup_percent"] = 0

        with self.assertRaisesRegex(ValueError, "total"):
            calculate_print_cost(**inputs, profit_margin_percent=99.9)

    def test_preserves_legacy_cost_breakdown_initialization(self):
        result = CostBreakdown(1, 2, 3, 4, 10, 1, 11)

        self.assertEqual(result.machine_cost, 0.0)
        self.assertEqual(result.quantity, 1)
        self.assertEqual(result.profit_margin_amount, 0.0)
        self.assertEqual(result.cost_per_item, 11)

    def test_calculates_unit_cost_for_multiple_items(self):
        result = calculate_print_cost(**self.inputs, quantity=4)
        self.assertAlmostEqual(result.cost_per_item, 22.066 / 4)
        self.assertAlmostEqual(result.cost_per_item * result.quantity, result.total)

    def test_rejects_invalid_quantities(self):
        for value in (0, -1, True, False, 1.5, "2", 10 ** 10000):
            with self.subTest(quantity=value):
                with self.assertRaises(ValueError):
                    calculate_print_cost(**self.inputs, quantity=value)


    def test_adds_filament_waste_to_material_cost(self):
        inputs = self.inputs.copy()
        inputs["filament_waste_percent"] = 10

        result = calculate_print_cost(**inputs)

        self.assertAlmostEqual(result.filament_base_grams, 100)
        self.assertAlmostEqual(result.filament_waste_grams, 10)
        self.assertAlmostEqual(result.total_filament_grams, 110)
        self.assertAlmostEqual(result.material_cost, 8.8)

    def test_rejects_filament_waste_calculation_overflow(self):
        inputs = self.inputs.copy()
        inputs["filament_grams"] = 1e308
        inputs["filament_waste_percent"] = 1e308

        with self.assertRaisesRegex(ValueError, "filament_waste_grams"):
            calculate_print_cost(**inputs)

    def test_cost_breakdown_rejects_invalid_direct_quantity(self):
        with self.assertRaisesRegex(ValueError, "positive integer"):
            CostBreakdown(1, 2, 3, 4, 10, 1, 11, quantity=0)

        with self.assertRaisesRegex(ValueError, "positive integer"):
            CostBreakdown(1, 2, 3, 4, 10, 1, 11, quantity=True)


    def test_returns_energy_usage_and_serializable_report(self):
        result = calculate_print_cost(**self.inputs)

        self.assertAlmostEqual(result.energy_kwh, 0.2)
        report = result.to_dict()
        self.assertAlmostEqual(report["energy_kwh"], 0.2)
        self.assertAlmostEqual(report["total_material_cost"], result.material_cost)
        self.assertAlmostEqual(report["cost_per_item"], result.total)
        self.assertEqual(report["quantity"], 1)
        self.assertAlmostEqual(
            report["filament_base_grams"] + report["filament_waste_grams"],
            report["total_filament_grams"],
        )


    def test_calculates_tax_separately_from_selling_price(self):
        inputs = self.inputs.copy()
        inputs["tax_percent"] = 5

        result = calculate_print_cost(**inputs)

        self.assertAlmostEqual(result.total, 22.066)
        self.assertAlmostEqual(result.tax_amount, 1.1033)
        self.assertAlmostEqual(result.customer_total, 23.1693)
        self.assertAlmostEqual(result.to_dict()["customer_total"], 23.1693)

    def test_applies_tax_after_target_profit_margin(self):
        inputs = self.inputs.copy()
        inputs["markup_percent"] = 0
        inputs["tax_percent"] = 5

        result = calculate_print_cost(**inputs, profit_margin_percent=20)

        self.assertAlmostEqual(result.total, 25.075)
        self.assertAlmostEqual(result.profit_margin_amount, 5.015)
        self.assertAlmostEqual(result.tax_amount, 1.25375)
        self.assertAlmostEqual(result.customer_total, 26.32875)

    def test_rejects_customer_total_overflow_after_tax(self):
        inputs = self.inputs.copy()
        inputs["other_costs"] = 1e308
        inputs["markup_percent"] = 0
        inputs["tax_percent"] = 100

        with self.assertRaisesRegex(ValueError, "customer_total"):
            calculate_print_cost(**inputs)


    def test_cost_breakdown_rejects_non_finite_and_negative_fields(self):
        with self.assertRaisesRegex(ValueError, "total must be finite"):
            CostBreakdown(1, 2, 3, 4, 10, 1, math.nan)

        with self.assertRaisesRegex(ValueError, "material_cost must be finite"):
            CostBreakdown(-1, 2, 3, 4, 10, 1, 11)

        with self.assertRaisesRegex(ValueError, "quantity is too large"):
            CostBreakdown(1, 2, 3, 4, 10, 1, 11, quantity=10 ** 10000)


if __name__ == "__main__":
    unittest.main()
