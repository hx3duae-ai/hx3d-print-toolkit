import unittest

from hx3d_print_toolkit import PackagingComponent, calculate_packaging_cost


class TestPackagingCost(unittest.TestCase):
    def test_calculates_material_waste_and_packing_labor(self):
        report = calculate_packaging_cost(
            order_quantity=10, components=[
                PackagingComponent("Box", 1, 2, 10),
                PackagingComponent("Label", 1, .5),
            ],
            packing_minutes_per_package=2, labor_rate_per_hour=30,
        )
        self.assertEqual(report.package_count, 10)
        self.assertAlmostEqual(report.material_cost, 27)
        self.assertAlmostEqual(report.packing_labor_minutes, 20)
        self.assertAlmostEqual(report.packing_labor_cost, 10)
        self.assertAlmostEqual(report.total_packaging_cost, 37)
        self.assertAlmostEqual(report.cost_per_order, 3.7)

    def test_rejects_invalid_component_waste(self):
        with self.assertRaises(ValueError):
            calculate_packaging_cost(
                order_quantity=1,
                components=[PackagingComponent("Box", 1, 1, -1)],
            )


if __name__ == "__main__":
    unittest.main()
