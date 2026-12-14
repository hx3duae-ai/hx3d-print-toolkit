import unittest

import hx3d_print_toolkit as toolkit


class TestPublicAPI(unittest.TestCase):
    def test_every_declared_public_symbol_is_importable(self):
        missing = [
            name for name in toolkit.__all__
            if not hasattr(toolkit, name)
        ]
        self.assertEqual(missing, [])

    def test_public_api_has_no_duplicate_names(self):
        self.assertEqual(len(toolkit.__all__), len(set(toolkit.__all__)))

    def test_latest_workflow_helpers_are_public(self):
        expected = {
            "inspect_dimensions",
            "allocate_spool_stock",
            "pack_rectangular_parts",
            "calculate_cost_sensitivity",
            "calculate_economic_order_quantity",
        }
        self.assertTrue(expected.issubset(set(toolkit.__all__)))


if __name__ == "__main__":
    unittest.main()
