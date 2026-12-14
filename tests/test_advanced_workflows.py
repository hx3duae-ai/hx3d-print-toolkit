import unittest
from datetime import date

from hx3d_print_toolkit import (
    FilamentMaterial, QuantityDiscountTier, PrintOrderItem,
    analyze_order_materials, calculate_multi_material_cost, calculate_print_order,
    calculate_quantity_discount, compare_production_actuals, create_customer_quote,
)


class TestAdvancedCalculatorWorkflows(unittest.TestCase):
    def setUp(self):
        self.order = calculate_print_order(
            [PrintOrderItem("Desk stand", 5, 4, 15), PrintOrderItem("Clip", 3, 1, 5)],
            discount_percent=5, tax_percent=5, currency_code="AED",
        )

    def test_customer_quote_hides_internal_cost_and_profit(self):
        quote = create_customer_quote(
            self.order, reference="HX-2026-001", issue_date=date(2026, 12, 14),
            valid_until=date(2026, 12, 21), terms="50% deposit",
        )
        data = quote.to_dict()
        self.assertEqual(data["reference"], "HX-2026-001")
        self.assertEqual(data["total"], self.order.customer_total)
        self.assertNotIn("profit", data)
        self.assertNotIn("total_cost", data)
        self.assertNotIn("unit_production_cost", data["lines"][0])

    def test_quote_rejects_expiry_before_issue(self):
        with self.assertRaises(ValueError):
            create_customer_quote(self.order, reference="Q1", issue_date=date(2026, 12, 14),
                                  valid_until=date(2026, 12, 13))

    def test_quantity_discount_selects_highest_eligible_tier(self):
        result = calculate_quantity_discount(
            quantity=30, subtotal=300,
            tiers=[QuantityDiscountTier(5, 2), QuantityDiscountTier(20, 7)],
        )
        self.assertEqual(result.matched_minimum_quantity, 20)
        self.assertAlmostEqual(result.discount_amount, 21)
        self.assertAlmostEqual(result.discounted_subtotal, 279)

    def test_quantity_discount_rejects_overlapping_or_excess_discount(self):
        with self.assertRaises(ValueError):
            calculate_quantity_discount(quantity=10, subtotal=100, tiers=[
                QuantityDiscountTier(5, 10), QuantityDiscountTier(5, 15)])
        with self.assertRaises(ValueError):
            calculate_quantity_discount(quantity=10, subtotal=100, tiers=[
                QuantityDiscountTier(5, 100, 1)])

    def test_planned_vs_actual_cost_and_profit(self):
        result = compare_production_actuals(
            planned_costs={"material": 20, "labor": 10},
            actual_costs={"material": 24, "labor": 8},
            planned_revenue=80, actual_revenue=90,
        )
        self.assertEqual(result.planned_profit, 50)
        self.assertEqual(result.actual_profit, 58)
        self.assertEqual(result.profit_variance, 8)
        self.assertEqual(result.metrics[1].direction, "over")

    def test_actuals_require_same_cost_metrics(self):
        with self.assertRaises(ValueError):
            compare_production_actuals(planned_costs={"material": 1}, actual_costs={},
                                       planned_revenue=2, actual_revenue=2)

    def test_aggregate_materials_per_product_and_color(self):
        black_white = calculate_multi_material_cost([
            FilamentMaterial("PLA Black", 20, 80, 5),
            FilamentMaterial("PLA White", 10, 100, 0),
        ])
        result = analyze_order_materials({"Stand": black_white, "Clip": black_white})
        self.assertEqual(len(result.lines), 4)
        self.assertAlmostEqual(result.total_filament_grams, 60)
        self.assertAlmostEqual(result.total_material_cost, black_white.total_material_cost * 2)


if __name__ == "__main__":
    unittest.main()
