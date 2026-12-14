import unittest
from decimal import Decimal

from hx3d_print_toolkit import (
    CURRENCIES, calculate_print_cost, convert_currency_amount,
    format_cost_report, format_currency_amount, get_calculator_labels,
    get_currency, search_currencies,
)


class TestCurrenciesAndLocalization(unittest.TestCase):
    def test_currency_catalog_has_unique_iso_codes(self):
        codes=[x.code for x in CURRENCIES]
        self.assertEqual(len(codes), 178)
        self.assertEqual(len(codes), len(set(codes)))
        self.assertIn("AED", codes)
        self.assertIn("USD", codes)
        self.assertIn("EUR", codes)
        self.assertTrue({"XCG","VED","XAU","XDR","XAD"}.issubset(codes))

    def test_withdrawn_currency_not_in_current_catalog(self):
        with self.assertRaises(ValueError): get_currency("BGN")

    def test_non_payment_iso_codes_have_no_format_precision(self):
        self.assertEqual(get_currency("XAU").category, "metal")
        with self.assertRaises(ValueError): format_currency_amount(1, "XAU")

    def test_lookup_is_case_insensitive(self):
        self.assertEqual(get_currency("aed").code, "AED")

    def test_search_by_code(self):
        self.assertEqual(search_currencies("AED")[0].code, "AED")

    def test_search_by_english_name(self):
        self.assertEqual(search_currencies("US dollar")[0].code, "USD")

    def test_search_by_arabic_name(self):
        self.assertEqual(search_currencies("درهم إماراتي", language="ar")[0].code, "AED")

    def test_search_supports_arabic_even_in_english_ui(self):
        self.assertEqual(search_currencies("دينار كويتي", language="en")[0].code, "KWD")

    def test_empty_search_returns_catalog_and_limit(self):
        self.assertEqual(len(search_currencies("", limit=5)), 5)

    def test_invalid_search_limit_rejected(self):
        with self.assertRaises(ValueError):
            search_currencies("USD", limit=0)

    def test_english_format_uses_currency_precision(self):
        self.assertEqual(format_currency_amount(1234.5, "USD"), "1,234.50 USD")
        self.assertEqual(format_currency_amount(1234.5, "JPY"), "1,235 JPY")

    def test_arabic_format_uses_arabic_separators_and_digits(self):
        self.assertEqual(format_currency_amount(1234.5, "AED", language="ar"), "١٬٢٣٤٫٥٠ AED")

    def test_currency_code_is_always_displayed(self):
        self.assertTrue(format_currency_amount(10, "EUR").endswith("EUR"))

    def test_invalid_currency_and_language_rejected(self):
        with self.assertRaises(ValueError): get_currency("ZZZ")
        with self.assertRaises(ValueError): get_calculator_labels("fr")

    def test_conversion_uses_explicit_rates(self):
        result=convert_currency_amount(10,"USD","AED",exchange_rates={"USD":1,"AED":"3.6725"})
        self.assertEqual(result,Decimal("36.7250"))

    def test_conversion_requires_both_rates(self):
        with self.assertRaises(ValueError):
            convert_currency_amount(10,"USD","AED",exchange_rates={"USD":1})

    def test_conversion_rejects_invalid_rates(self):
        with self.assertRaises(ValueError):
            convert_currency_amount(10,"USD","AED",exchange_rates={"USD":1,"AED":0})

    def test_cost_report_localizes_without_changing_calculation(self):
        cost=calculate_print_cost(filament_grams=100,filament_price_per_kg=80,
            print_hours=2,printer_power_watts=100,electricity_price_per_kwh=.3)
        report=format_cost_report(cost,"AED",language="ar")
        self.assertEqual(report["direction"],"rtl")
        self.assertIn("material_cost",report["values"])
        self.assertEqual(cost.material_cost,8)

    def test_calculator_accepts_currency_and_language_metadata(self):
        cost=calculate_print_cost(filament_grams=10,filament_price_per_kg=80,
            print_hours=1,printer_power_watts=0,electricity_price_per_kwh=0,
            currency_code="aed",language="ar")
        self.assertEqual(cost.currency_code,"AED")
        self.assertEqual(cost.language,"ar")
        self.assertEqual(format_cost_report(cost)["direction"],"rtl")
        self.assertEqual(cost.to_dict()["currency_code"],"AED")

    def test_unknown_currency_rejected_by_calculator(self):
        with self.assertRaises(ValueError):
            calculate_print_cost(filament_grams=1,filament_price_per_kg=1,print_hours=1,
                printer_power_watts=0,electricity_price_per_kwh=0,currency_code="ZZZ")

    def test_format_report_english_direction(self):
        cost=calculate_print_cost(filament_grams=10,filament_price_per_kg=80,
            print_hours=1,printer_power_watts=0,electricity_price_per_kwh=0)
        self.assertEqual(format_cost_report(cost,"USD")["direction"],"ltr")


if __name__ == "__main__":
    unittest.main()
