import unittest

import hx3d_print_toolkit as toolkit


class TestPublicAPICompatibility(unittest.TestCase):
    def test_every_declared_public_export_resolves(self):
        self.assertEqual(len(toolkit.__all__), len(set(toolkit.__all__)))
        missing = [name for name in toolkit.__all__ if not hasattr(toolkit, name)]
        self.assertEqual(missing, [])

    def test_existing_core_api_symbols_remain_available(self):
        for name in (
            "calculate_print_cost", "analyze_stl", "analyze_3mf",
            "analyze_3mf_geometry", "repair_3mf", "repair_3mf_file",
            "calculate_order_cost", "compare_materials",
        ):
            with self.subTest(symbol=name):
                self.assertTrue(hasattr(toolkit, name))


if __name__ == "__main__":
    unittest.main()
