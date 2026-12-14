import unittest

from hx3d_print_toolkit import (
    ReturnDisposition, calculate_return_impact, calculate_warranty_reserve,
    ProductPerformanceInput, analyze_product_profitability, forecast_demand,
    calculate_reorder_policy, InventoryLot, value_material_inventory,
    MaterialConsumptionInput, compare_material_consumption,
    WasteObservation, analyze_material_waste,
)


class TestCommercialAndStockWaveTwo(unittest.TestCase):
    def test_return_impact_classifies_all_returns_and_values_salvage(self):
        report = calculate_return_impact(ReturnDisposition(
            returned_units=10, refunded_units=8, restockable_units=4,
            rework_units=3, scrapped_units=3, refund_per_unit=20,
            return_shipping_cost=5, inspection_cost_per_unit=1,
            restock_cost_per_unit=2, rework_cost_per_unit=4,
            salvage_value_per_scrapped_unit=1,
        ))
        self.assertAlmostEqual(report.total_return_impact, 192)
        self.assertAlmostEqual(report.cost_per_returned_unit, 19.2)
        self.assertEqual(report.disposition_units, 10)

    def test_return_impact_rejects_incomplete_disposition(self):
        with self.assertRaises(ValueError):
            calculate_return_impact(ReturnDisposition(
                10, 8, 4, 2, 2, 20,
            ))

    def test_warranty_reserve_expected_claims_and_contingency(self):
        report = calculate_warranty_reserve(
            units_covered=100, claim_rate_percent=5,
            parts_cost_per_claim=8, labor_hours_per_claim=.5,
            labor_rate_per_hour=20, shipping_per_claim=2,
            contingency_percent=10,
        )
        self.assertEqual(report.expected_claims, 5)
        self.assertEqual(report.reserve_per_claim, 20)
        self.assertEqual(report.expected_warranty_cost, 100)
        self.assertAlmostEqual(report.recommended_reserve, 110)

    def test_product_profitability_ranks_profit_and_margin_separately(self):
        report = analyze_product_profitability([
            ProductPerformanceInput("Stand", 20, 300, 180, 30),
            ProductPerformanceInput("Clip", 50, 200, 80, 100),
        ])
        self.assertEqual(report.most_profitable_product, "Stand")
        self.assertEqual(report.highest_contribution_margin_product, "Clip")
        self.assertEqual(report.total_revenue, 500)
        self.assertEqual(report.total_operating_profit, 110)
        self.assertEqual(report.products[0].operating_profit, 90)

    def test_forecast_weighted_average_and_trend(self):
        report = forecast_demand([10, 20, 30], periods_ahead=2, trend_factor=.5)
        self.assertAlmostEqual(report.weighted_average_per_period, 23.3333333333)
        self.assertAlmostEqual(report.trend_per_period, 5)
        self.assertAlmostEqual(report.forecast[0], 28.3333333333)
        self.assertAlmostEqual(report.forecast[1], 33.3333333333)

    def test_forecast_rejects_mismatched_weights(self):
        with self.assertRaises(ValueError):
            forecast_demand([10, 20], weights=[1])

    def test_reorder_policy_includes_lead_time_demand_and_minimum_spools(self):
        report = calculate_reorder_policy(
            average_daily_usage_grams=100, supplier_lead_time_days=5,
            on_hand_grams=600, reserved_grams=100, safety_stock_grams=200,
            spool_weight_grams=1000, minimum_order_spools=2,
        )
        self.assertEqual(report.reorder_point_grams, 700)
        self.assertTrue(report.should_reorder)
        self.assertEqual(report.suggested_spools, 2)
        self.assertEqual(report.suggested_order_grams, 2000)

    def test_inventory_valuation_weighted_average_and_fifo_issue(self):
        report = value_material_inventory([
            InventoryLot("L1", 1000, 80),
            InventoryLot("L2", 500, 100),
        ], issue_quantity_grams=1200)
        self.assertEqual(report.total_quantity_grams, 1500)
        self.assertAlmostEqual(report.weighted_average_cost_per_kg, 86.6666666667)
        self.assertAlmostEqual(report.fifo_issue_cost, 100)
        self.assertAlmostEqual(report.remaining_fifo_value, 30)
        self.assertEqual(report.remaining_lots[0].lot_id, "L2")
        self.assertEqual(report.remaining_lots[0].quantity_grams, 300)

    def test_inventory_issue_cannot_exceed_stock(self):
        with self.assertRaises(ValueError):
            value_material_inventory([InventoryLot("L1", 10, 10)], issue_quantity_grams=11)

    def test_material_consumption_variance_by_material(self):
        report = compare_material_consumption([
            MaterialConsumptionInput("PLA Black", 100, 120, 80),
            MaterialConsumptionInput("PETG White", 50, 40, 100),
        ])
        self.assertEqual(report.planned_grams, 150)
        self.assertEqual(report.actual_grams, 160)
        self.assertAlmostEqual(report.total_cost_variance, .6)
        self.assertEqual(report.materials[0].status, "over")

    def test_waste_source_analysis_ranks_cost(self):
        report = analyze_material_waste([
            WasteObservation("Supports", 10, 80),
            WasteObservation("Purge", 5, 80),
            WasteObservation("Supports", 20, 100),
        ])
        self.assertEqual(report.total_waste_grams, 35)
        self.assertAlmostEqual(report.total_waste_cost, 3.2)
        self.assertEqual(report.highest_cost_source, "Supports")
        self.assertAlmostEqual(report.sources[0].estimated_cost, 2.8)


if __name__ == "__main__":
    unittest.main()
