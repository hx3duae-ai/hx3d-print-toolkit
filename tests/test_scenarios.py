import unittest

from hx3d_print_toolkit import compare_pricing_scenarios


class TestPricingScenarios(unittest.TestCase):
    def test_compares_quantity_and_price_grid(self):
        result = compare_pricing_scenarios(
            unit_variable_cost=7, quantities=[10, 20],
            selling_prices=[12, 15], fixed_costs=20,
            payment_fee_percent=2, tax_percent=5,
        )
        self.assertEqual(len(result.scenarios), 4)
        scenario = result.scenarios[1]
        self.assertEqual(scenario.quantity, 10)
        self.assertEqual(scenario.selling_price_per_item, 15)
        self.assertAlmostEqual(scenario.payment_fee, 3)
        self.assertAlmostEqual(scenario.tax_amount, 7.5)
        self.assertAlmostEqual(scenario.profit, 57)
        self.assertIsNotNone(scenario.break_even_quantity)
        self.assertGreaterEqual(result.best_profit_scenario_index, 0)

    def test_reports_no_break_even_when_contribution_is_non_positive(self):
        result = compare_pricing_scenarios(
            unit_variable_cost=10, quantities=[5], selling_prices=[10],
        )
        self.assertIsNone(result.scenarios[0].break_even_quantity)

    def test_caps_scenario_grid(self):
        with self.assertRaises(ValueError):
            compare_pricing_scenarios(
                unit_variable_cost=1, quantities=list(range(1, 30)),
                selling_prices=list(range(1, 30)),
            )


if __name__ == "__main__":
    unittest.main()
