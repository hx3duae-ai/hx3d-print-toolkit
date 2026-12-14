import unittest

from hx3d_print_toolkit import (
    MaterialSupplierOffer, SupplierBulkTier, compare_material_supplier_offers,
)


class TestSupplierComparison(unittest.TestCase):
    def test_compares_delivered_prices_and_bulk_discounts(self):
        result = compare_material_supplier_offers(
            required_grams=1500,
            offers=[
                MaterialSupplierOffer(
                    "Supplier A", "PLA Black", 1000, 80, shipping_cost=10,
                    bulk_tiers=(SupplierBulkTier(2, 10),), currency_code="AED",
                ),
                MaterialSupplierOffer(
                    "Supplier B", "PLA Black", 750, 60, shipping_cost=12,
                    bulk_tiers=(SupplierBulkTier(2, 5),),
                    free_shipping_minimum_spools=2, currency_code="AED",
                ),
            ],
        )
        self.assertEqual(result.recommended_supplier, "Supplier B")
        a, b = result.results[1], result.results[0]
        self.assertEqual(a.spools_to_buy, 2)
        self.assertAlmostEqual(a.total_purchase_cost, 154)
        self.assertAlmostEqual(a.allocated_cost_for_required_grams, 115.5)
        self.assertEqual(b.spools_to_buy, 2)
        self.assertEqual(b.shipping_cost, 0)
        self.assertAlmostEqual(b.total_purchase_cost, 114)
        self.assertAlmostEqual(b.landed_cost_per_kg, 76)

    def test_rejects_mixed_material_or_currency(self):
        with self.assertRaises(ValueError):
            compare_material_supplier_offers(required_grams=100, offers=[
                MaterialSupplierOffer("A", "PLA", 1000, 50),
                MaterialSupplierOffer("B", "PETG", 1000, 60),
            ])
        with self.assertRaises(ValueError):
            compare_material_supplier_offers(required_grams=100, offers=[
                MaterialSupplierOffer("A", "PLA", 1000, 50, currency_code="AED"),
                MaterialSupplierOffer("B", "PLA", 1000, 60, currency_code="USD"),
            ])

    def test_rejects_invalid_bulk_thresholds(self):
        with self.assertRaises(ValueError):
            compare_material_supplier_offers(required_grams=100, offers=[
                MaterialSupplierOffer("A", "PLA", 1000, 50, bulk_tiers=(
                    SupplierBulkTier(10, 5), SupplierBulkTier(5, 10),
                )),
            ])


if __name__ == "__main__":
    unittest.main()
