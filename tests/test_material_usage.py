import unittest

from hx3d_print_toolkit import (
    FilamentMaterial, analyze_order_materials, calculate_multi_material_cost,
    summarize_order_materials_by_material,
)


class TestMaterialUsageSummary(unittest.TestCase):
    def test_groups_same_material_across_products(self):
        report = calculate_multi_material_cost([
            FilamentMaterial("PLA Black", 20, 80, 5),
            FilamentMaterial("PLA White", 10, 100, 0),
        ])
        analysis = analyze_order_materials({"Stand": report, "Clip": report})
        summary = summarize_order_materials_by_material(analysis)
        self.assertEqual(len(summary.groups), 2)
        black = next(item for item in summary.groups if item.material_name == "PLA Black")
        self.assertEqual(black.product_names, ("Clip", "Stand"))
        self.assertAlmostEqual(black.filament_grams, 40)
        self.assertAlmostEqual(black.waste_grams, 2)
        self.assertAlmostEqual(black.total_grams, 42)
        self.assertAlmostEqual(black.material_cost, 3.36)
        self.assertAlmostEqual(black.effective_cost_per_kg, 80)

    def test_rejects_wrong_analysis_type(self):
        with self.assertRaises(ValueError):
            summarize_order_materials_by_material({})


if __name__ == "__main__":
    unittest.main()
