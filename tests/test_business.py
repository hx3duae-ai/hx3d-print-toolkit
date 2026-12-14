import math
import unittest

from hx3d_print_toolkit import calculate_break_even, project_profit


class TestBusinessPlanning(unittest.TestCase):
    def test_calculates_break_even_quantity(self):
        result = calculate_break_even(
            fixed_costs=100,
            selling_price_per_item=20,
            variable_cost_per_item=12,
        )
        self.assertEqual(result.break_even_quantity, 13)
        self.assertAlmostEqual(result.contribution_per_item, 8)
        self.assertAlmostEqual(result.contribution_margin_percent, 40)
        self.assertAlmostEqual(result.break_even_revenue, 260)

    def test_zero_fixed_costs_has_zero_break_even_units(self):
        result = calculate_break_even(
            fixed_costs=0,
            selling_price_per_item=20,
            variable_cost_per_item=12,
        )
        self.assertEqual(result.break_even_quantity, 0)

    def test_rejects_non_positive_contribution(self):
        for price, variable in ((10, 10), (9, 10)):
            with self.subTest(price=price):
                with self.assertRaisesRegex(ValueError, "must exceed"):
                    calculate_break_even(
                        fixed_costs=100,
                        selling_price_per_item=price,
                        variable_cost_per_item=variable,
                    )

    def test_projects_profit_and_loss(self):
        result = project_profit(
            quantity=10,
            selling_price_per_item=20,
            variable_cost_per_item=12,
            fixed_costs=50,
        )
        self.assertAlmostEqual(result.revenue, 200)
        self.assertAlmostEqual(result.total_costs, 170)
        self.assertAlmostEqual(result.profit, 30)
        self.assertAlmostEqual(result.profit_margin_percent, 15)

    def test_supports_loss_projection(self):
        result = project_profit(
            quantity=2,
            selling_price_per_item=10,
            variable_cost_per_item=12,
        )
        self.assertAlmostEqual(result.profit, -4)
        self.assertLess(result.profit_margin_percent, 0)

    def test_zero_revenue_has_zero_margin(self):
        result = project_profit(
            quantity=0,
            selling_price_per_item=10,
            variable_cost_per_item=5,
        )
        self.assertEqual(result.profit_margin_percent, 0)

    def test_rejects_invalid_numbers_and_quantities(self):
        for value in (True, math.nan, math.inf, -1, "10"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    project_profit(
                        quantity=1,
                        selling_price_per_item=value,
                        variable_cost_per_item=1,
                    )
        for quantity in (True, -1, 1.5):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    project_profit(
                        quantity=quantity,
                        selling_price_per_item=10,
                        variable_cost_per_item=1,
                    )

    def test_rejects_break_even_quantity_overflow(self):
        with self.assertRaisesRegex(ValueError, "break_even_quantity is too large"):
            calculate_break_even(
                fixed_costs=1e308,
                selling_price_per_item=1e-308,
                variable_cost_per_item=0,
            )

    def test_rejects_arithmetic_overflow(self):
        with self.assertRaisesRegex(ValueError, "too large"):
            project_profit(
                quantity=10**300,
                selling_price_per_item=1e100,
                variable_cost_per_item=1,
            )


if __name__ == "__main__":
    unittest.main()
