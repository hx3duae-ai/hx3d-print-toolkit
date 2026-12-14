import math
import unittest

from hx3d_print_toolkit import (
    FilamentMaterial,
    MultiMaterialCostBreakdown,
    calculate_multi_material_cost,
    calculate_print_cost,
)


class TestMultiMaterialCost(unittest.TestCase):

    def test_calculates_multiple_materials_and_waste(self):
        result = calculate_multi_material_cost([
            FilamentMaterial(
                name="PLA Black",
                filament_grams=100,
                price_per_kg=80,
            ),
            FilamentMaterial(
                name="PLA White",
                filament_grams=50,
                price_per_kg=100,
                waste_percent=10,
            ),
        ])

        self.assertIsInstance(result, MultiMaterialCostBreakdown)
        self.assertEqual(len(result.items), 2)
        self.assertAlmostEqual(result.items[0].material_cost, 8.0)
        self.assertAlmostEqual(result.items[1].waste_grams, 5.0)
        self.assertAlmostEqual(result.items[1].total_grams, 55.0)
        self.assertAlmostEqual(result.items[1].material_cost, 5.5)
        self.assertAlmostEqual(result.filament_grams, 150)
        self.assertAlmostEqual(result.waste_grams, 5)
        self.assertAlmostEqual(result.total_filament_grams, 155)
        self.assertAlmostEqual(result.total_material_cost, 13.5)

    def test_returns_json_friendly_report(self):
        result = calculate_multi_material_cost([
            FilamentMaterial("PETG", 100, 60)
        ])

        report = result.to_dict()
        self.assertEqual(report["items"][0]["name"], "PETG")
        self.assertAlmostEqual(report["total_material_cost"], 6.0)
        self.assertAlmostEqual(report["total_filament_grams"], 100)

    def test_rejects_empty_material_collection(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            calculate_multi_material_cost([])

    def test_rejects_wrong_material_item_type(self):
        with self.assertRaisesRegex(ValueError, "FilamentMaterial"):
            calculate_multi_material_cost(["PLA"])

    def test_rejects_empty_material_name(self):
        with self.assertRaisesRegex(ValueError, "name must not be empty"):
            calculate_multi_material_cost([
                FilamentMaterial("  ", 100, 80)
            ])

    def test_rejects_invalid_numeric_values(self):
        invalid_materials = [
            FilamentMaterial("PLA", -1, 80),
            FilamentMaterial("PLA", 100, math.nan),
            FilamentMaterial("PLA", 100, 80, waste_percent=math.inf),
            FilamentMaterial("PLA", True, 80),
        ]

        for material in invalid_materials:
            with self.subTest(material=material):
                with self.assertRaises(ValueError):
                    calculate_multi_material_cost([material])

    def test_rejects_material_cost_overflow(self):
        with self.assertRaisesRegex(ValueError, "material_cost"):
            calculate_multi_material_cost([
                FilamentMaterial("PLA", 1e308, 1e308)
            ])


    def test_uses_multi_material_result_in_full_print_cost(self):
        materials = calculate_multi_material_cost([
            FilamentMaterial("PLA Black", 100, 80),
            FilamentMaterial("PLA White", 50, 100),
        ])

        result = calculate_print_cost(
            filament_grams=0,
            filament_price_per_kg=0,
            print_hours=0,
            printer_power_watts=0,
            electricity_price_per_kwh=0,
            additional_material_cost=materials.total_material_cost,
        )

        self.assertAlmostEqual(result.material_cost, 0)
        self.assertAlmostEqual(result.additional_material_cost, 13)
        self.assertAlmostEqual(result.total_material_cost, 13)
        self.assertAlmostEqual(result.subtotal, 13)


if __name__ == "__main__":
    unittest.main()
