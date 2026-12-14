import unittest

from hx3d_print_toolkit import (
    MaterialReplenishmentRequest, plan_filament_replenishment,
)


class TestFilamentReplenishment(unittest.TestCase):
    def test_plans_whole_spools_after_reservations_and_safety_stock(self):
        plan = plan_filament_replenishment([
            MaterialReplenishmentRequest(
                "PLA Black", required_grams=1200, on_hand_grams=800,
                reserved_grams=100, safety_stock_grams=200, spool_weight_grams=1000,
            ),
            MaterialReplenishmentRequest(
                "PETG White", required_grams=500, on_hand_grams=300,
                reserved_grams=50, safety_stock_grams=100, spool_weight_grams=250,
                minimum_order_spools=2,
            ),
        ])
        self.assertEqual(plan.total_spools_to_buy, 3)
        self.assertEqual(plan.materials_requiring_purchase, 2)
        self.assertEqual(plan.items[0].shortage_grams, 700)
        self.assertEqual(plan.items[0].spools_to_buy, 1)
        self.assertEqual(plan.items[0].projected_stock_after_demand_grams, 500)
        self.assertEqual(plan.items[1].spools_to_buy, 2)
        self.assertTrue(all(item.safety_stock_met for item in plan.items))

    def test_no_purchase_when_usable_stock_covers_demand_and_buffer(self):
        plan = plan_filament_replenishment([
            MaterialReplenishmentRequest("PLA", 500, 1000, 100, 200, 1000),
        ])
        self.assertTrue(plan.fully_covered_without_purchase)
        self.assertEqual(plan.total_spools_to_buy, 0)
        self.assertEqual(plan.items[0].surplus_above_safety_stock_grams, 200)

    def test_rejects_reserved_stock_above_on_hand_and_duplicate_material(self):
        with self.assertRaises(ValueError):
            plan_filament_replenishment([
                MaterialReplenishmentRequest("PLA", 10, 5, reserved_grams=6),
            ])
        with self.assertRaises(ValueError):
            plan_filament_replenishment([
                MaterialReplenishmentRequest("PLA", 10, 100),
                MaterialReplenishmentRequest("pla", 10, 100),
            ])


if __name__ == "__main__":
    unittest.main()
