import unittest

from hx3d_print_toolkit import compare_make_or_buy


class TestMakeOrBuy(unittest.TestCase):
    def test_compares_internal_cost_with_landed_outsource_quote(self):
        report = compare_make_or_buy(
            quantity=20, in_house_fixed_cost=100,
            in_house_variable_cost_per_unit=3, outsource_unit_price=5,
            outsource_shipping_cost=10, outsource_quality_check_cost=10,
        )
        self.assertEqual(report.in_house_total_cost, 160)
        self.assertEqual(report.outsource_total_cost, 120)
        self.assertEqual(report.lower_cost_option, "outsource")
        self.assertEqual(report.savings, 40)
        self.assertEqual(report.break_even_quantity, 40)

    def test_equal_variable_costs_have_no_unique_crossover(self):
        report = compare_make_or_buy(
            quantity=10, in_house_fixed_cost=50,
            in_house_variable_cost_per_unit=5, outsource_unit_price=5,
        )
        self.assertIsNone(report.break_even_quantity)

    def test_rejects_zero_quantity(self):
        with self.assertRaises(ValueError):
            compare_make_or_buy(
                quantity=0, in_house_fixed_cost=1,
                in_house_variable_cost_per_unit=1, outsource_unit_price=1,
            )


if __name__ == "__main__":
    unittest.main()
