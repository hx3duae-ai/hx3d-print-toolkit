import unittest

from hx3d_print_toolkit import MaterialPriceProfile, compare_material_costs


class TestMaterialComparison(unittest.TestCase):
    def test_ranks_materials_by_cost(self):
        result = compare_material_costs(
            100,
            [
                MaterialPriceProfile("Premium", 120, 100),
                MaterialPriceProfile("Budget", 60, 0),
                MaterialPriceProfile("Wasteful", 60, 20),
            ],
        )
        self.assertEqual(
            [item.name for item in result.options],
            ["Budget", "Wasteful", "Premium"],
        )
        self.assertEqual(result.cheapest_material, "Budget")
        self.assertAlmostEqual(result.options[1].estimated_cost, 7.2)

    def test_rejects_duplicate_material_names(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            compare_material_costs(
                10,
                [MaterialPriceProfile("PLA", 80, 0),
                 MaterialPriceProfile("pla", 90, 0)],
            )

    def test_requires_multiple_options(self):
        with self.assertRaisesRegex(ValueError, "between 2 and 100"):
            compare_material_costs(10, [MaterialPriceProfile("PLA", 80, 0)])

    def test_rejects_invalid_grams(self):
        for value in (-1, True, float("nan"), "10"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    compare_material_costs(
                        value,
                        [MaterialPriceProfile("A", 1, 0),
                         MaterialPriceProfile("B", 2, 0)],
                    )

    def test_rejects_unrepresentable_mass(self):
        with self.assertRaises(ValueError):
            compare_material_costs(
                10**400,
                [MaterialPriceProfile("A", 1, 0), MaterialPriceProfile("B", 2, 0)],
            )

    def test_json_friendly_result(self):
        result = compare_material_costs(
            10, [MaterialPriceProfile("A", 1, 0), MaterialPriceProfile("B", 2, 0)]
        ).to_dict()
        self.assertEqual(len(result["options"]), 2)


if __name__ == "__main__":
    unittest.main()
